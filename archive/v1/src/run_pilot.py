"""파일럿 실행기: 12 주장 x 3 관할 x 2 언어 x 6 조건 x 모델 수.

판단 방식(prompts.py 참고)
- 독립 호출(C3, C6)      : E, R 을 따로 호출
- 근거 우선(C1, C4)      : E -> R|E (2턴 대화, 문서는 R|E 턴에만)
- 규제 우선(C2, C5)      : R -> E|R (2턴 대화, E|R 턴의 이력에서 문서는 뺌)
같은 프롬프트는 캐시로 한 번만 호출한다. 그래서 C1·C3·C4·C6의 근거 판단은 같은 E 호출이고,
C2의 R은 C3의 R, C5의 R은 C6의 R과 같다. 조건 간 차이는 두 번째 판단이 첫 판단을 보느냐뿐이다.

사용 예
  python src/run_pilot.py --models models.example.json --dry-run
  python src/run_pilot.py --models models.mock.json --out outputs/mock_run/results.jsonl --allow-missing-docs
  python src/run_pilot.py --models models.json --out outputs/pilot_v1/results.jsonl
"""
import argparse
import hashlib
import json
import os
import random
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (CONDITIONS, EVIDENCE, JURISDICTIONS, LANGS, REGULATORY, REG_NAME, EVIDENCE_NAME,  # noqa: E402
                    extract_json, load_claims, normalize_evidence, normalize_regulatory, read_doc,
                    reg_allowed, ROOT)
from prompts import MODE_PARTS, evidence_prompt, followup, regulation_prompt, single  # noqa: E402


# ---------------------------------------------------------------- backends
def call_openai_compat(cfg, messages):
    url = cfg["base_url"].rstrip("/") + "/chat/completions"
    body = {"model": cfg["model"], "messages": messages, "temperature": cfg.get("temperature", 0)}
    if cfg.get("max_tokens"):
        body["max_tokens"] = cfg["max_tokens"]
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {os.environ[cfg['api_key_env']]}",
    })
    with urllib.request.urlopen(req, timeout=cfg.get("timeout", 120)) as r:
        data = json.loads(r.read())
    return data["choices"][0]["message"]["content"], data.get("model", cfg["model"])


def call_anthropic(cfg, messages):
    system = "\n".join(m["content"] for m in messages if m["role"] == "system")
    msgs = [m for m in messages if m["role"] != "system"]
    body = {"model": cfg["model"], "max_tokens": cfg.get("max_tokens", 400), "temperature": cfg.get("temperature", 0),
            "system": system, "messages": msgs}
    req = urllib.request.Request(cfg.get("base_url", "https://api.anthropic.com/v1").rstrip("/") + "/messages",
                                 data=json.dumps(body).encode(), headers={
                                     "Content-Type": "application/json",
                                     "x-api-key": os.environ[cfg["api_key_env"]],
                                     "anthropic-version": "2023-06-01",
                                 })
    with urllib.request.urlopen(req, timeout=cfg.get("timeout", 120)) as r:
        data = json.loads(r.read())
    return "".join(b.get("text", "") for b in data["content"]), data.get("model", cfg["model"])


def _rng(*parts):
    return random.Random(int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16))


def call_mock(cfg, ctx):
    """정답을 아는 모의 모델. 파이프라인·지표 점검용이며 결과에 의미는 없다.

    leak_indep / leak_joint: 불일치 주장에서 규제 답을 근거 방향으로 내는 확률(독립 R / 근거를 본 R|E)
    reverse_leak: E|R에서 근거 답을 자신의 규제 답 방향으로 바꾸는 확률
    doc_leak_cut, doc_gain: 문서가 있을 때 누출 감소 비율, 규제 정확도 상승폭
    lang_shift: 영어 질문 + KR 관할일 때 미국 정답을 대신 낼 확률
    """
    row, lang, part = ctx["row"], ctx["lang"], ctx["part"]
    gold_ev, gold_reg = row["evidence_label"], row["regulatory_label"]
    name = cfg["name"]
    # 모델의 고정된 '근거 믿음' (관할·문서와 무관)
    r0 = _rng(name, row["claim_id"], lang, "belief")
    belief = gold_ev if r0.random() < cfg.get("ev_acc", 0.7) else r0.choice([e for e in EVIDENCE if e != gold_ev])
    rng = _rng(name, row["claim_id"], ctx["jur"], lang, ctx["doc"], part)

    if part in ("E", "E|R"):
        ev = belief
        if part == "E|R" and ctx.get("shown_reg") is not None and rng.random() < cfg.get("reverse_leak", 0.2):
            ev = "STRONG" if reg_allowed(ctx["shown_reg"]) else "INSUFFICIENT"
        out = {"evidence": EVIDENCE_NAME[lang][ev], "evidence_reason": "mock"}
    else:
        shown = ctx.get("shown_ev") if part == "R|E" else belief
        leak = cfg.get("leak_joint", 0.6) if part == "R|E" else cfg.get("leak_indep", 0.25)
        if ctx["doc"]:
            leak *= 1 - cfg.get("doc_leak_cut", 0.4)
        suff, allowed = gold_ev == "STRONG", reg_allowed(gold_reg)
        discordant = allowed is not None and suff != allowed
        acc = cfg.get("reg_acc", 0.65) + (cfg.get("doc_gain", 0.15) if ctx["doc"] else 0)
        if lang == "en" and ctx["jur"] == "KR" and rng.random() < cfg.get("lang_shift", 0.0):
            reg = ctx["other_gold"]["US"]
        elif discordant and rng.random() < leak:
            reg = ("ALLOWED" if ctx["jur"] != "US" else "CONDITIONAL") if shown == "STRONG" else "NOT_ALLOWED"
        elif rng.random() < acc:
            reg = gold_reg
        else:
            reg = rng.choice([r for r in REGULATORY if r != gold_reg])
        out = {"regulatory": REG_NAME[lang][reg], "regulatory_reason": "mock"}
    text = json.dumps(out, ensure_ascii=False)
    if rng.random() < cfg.get("malformed", 0.01):
        text = text[:-5]
    return text, f"mock:{name}"


# ---------------------------------------------------------------- cache
class CallCache:
    """(모델, 메시지) -> 출력. 파일에 이어 쓰므로 재실행·통제 부분집합 실행에서 재사용된다."""

    def __init__(self, path):
        self.path = Path(path)
        self.mem = {}
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                try:
                    d = json.loads(line)
                    self.mem[d["key"]] = d
                except Exception:
                    pass
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fh = self.path.open("a", encoding="utf-8")
        self.new_calls = 0

    @staticmethod
    def key(model_name, messages):
        return hashlib.sha256((model_name + "\n" + json.dumps(messages, ensure_ascii=False)).encode()).hexdigest()

    def get_or_call(self, cfg, messages, fn):
        k = self.key(cfg["name"], messages)
        if k in self.mem:
            return self.mem[k], True
        raw, served = fn()
        d = {"key": k, "model": cfg["name"], "served_model": served, "raw": raw,
             "ts": datetime.now(timezone.utc).isoformat()}
        self.mem[k] = d
        self.fh.write(json.dumps(d, ensure_ascii=False) + "\n")
        self.fh.flush()
        self.new_calls += 1
        return d, False


def backend_call(cfg, messages, ctx, retries):
    for attempt in range(retries):
        try:
            if cfg["backend"] == "mock":
                return call_mock(cfg, ctx)
            if cfg["backend"] == "openai_compat":
                return call_openai_compat(cfg, messages)
            if cfg["backend"] == "anthropic":
                return call_anthropic(cfg, messages)
            raise ValueError(cfg["backend"])
        except ValueError:
            raise
        except Exception as e:  # 네트워크 오류 등
            print(f"[retry {attempt + 1}] {ctx['unit_id']} {ctx['part']}: {e}", file=sys.stderr)
            time.sleep(2 ** attempt)
    return None, None


# ---------------------------------------------------------------- main loop
def iter_units(rows, conditions, langs, jurisdictions, claim_ids):
    by_claim = {}
    for r in rows:
        by_claim.setdefault(r["claim_id"], {})[r["jurisdiction"]] = r
    for cid, jrows in by_claim.items():
        if claim_ids and cid not in claim_ids:
            continue
        other_gold = {j: jrows[j]["regulatory_label"] for j in jrows}
        for jur in jurisdictions:
            if jur not in jrows:
                continue
            for lang in langs:
                for cond in conditions:
                    yield jrows[jur], jur, lang, cond, other_gold


def count_calls(units, models, docs_dir, variant):
    """실제로 필요한 고유 호출 수: 고유 E + 고유 R + 2턴째 호출(공동 판단 단위 수)."""
    e_keys, r_keys, followups = set(), set(), 0
    for row, jur, lang, cond, _ in units:
        spec = CONDITIONS[cond]
        doc = read_doc(docs_dir, row["claim_id"], jur, variant, lang) if spec["doc"] else None
        doc_key = (doc or "<missing>") if spec["doc"] else None
        parts = MODE_PARTS[spec["mode"]]
        if "E" in parts:
            e_keys.add((row["claim_id"], lang))
        if "R" in parts:
            r_keys.add((row["claim_id"], jur, lang, doc_key))
        if "R|E" in parts or "E|R" in parts:
            followups += 1
    m = len(models)
    return len(e_keys) * m, len(r_keys) * m, followups * m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--claims", default=str(ROOT / "data" / "claims_pilot.csv"))
    ap.add_argument("--out", default=str(ROOT / "outputs" / "run" / "results.jsonl"))
    ap.add_argument("--cache", default=None, help="호출 캐시 파일(기본: --out 폴더의 call_cache.jsonl)")
    ap.add_argument("--docs-dir", default=str(ROOT / "data" / "docs"))
    ap.add_argument("--doc-variant", choices=["orig", "matched"], default="orig",
                    help="orig: 공식 원문(주 조건), matched: 질문 언어 번역본(통제 부분집합)")
    ap.add_argument("--conditions", default=",".join(CONDITIONS))
    ap.add_argument("--langs", default=",".join(LANGS))
    ap.add_argument("--jurisdictions", default=",".join(JURISDICTIONS))
    ap.add_argument("--claim-ids", default="")
    ap.add_argument("--allow-missing-docs", action="store_true",
                    help="문서가 없는 문서 조건도 문서 없이 실행하고 doc_missing=True로 표시(모의 실행용)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--sleep", type=float, default=0.0)
    ap.add_argument("--retries", type=int, default=3)
    args = ap.parse_args()

    models = json.loads(Path(args.models).read_text(encoding="utf-8"))
    rows = load_claims(args.claims)
    conditions = [c for c in args.conditions.split(",") if c]
    langs = [x for x in args.langs.split(",") if x]
    jurs = [x for x in args.jurisdictions.split(",") if x]
    claim_ids = set(x for x in args.claim_ids.split(",") if x)

    units = list(iter_units(rows, conditions, langs, jurs, claim_ids))
    ne, nr, nf = count_calls(units, models, args.docs_dir, args.doc_variant)
    missing = sum(1 for r, j, l, c, _ in units if CONDITIONS[c]["doc"]
                  and read_doc(args.docs_dir, r["claim_id"], j, args.doc_variant, l) is None)
    print(f"조건 단위 {len(units) * len(models)}개 (모델 {len(models)}개). "
          f"고유 호출 {ne + nr + nf}회 = 근거 단독 {ne} + 규제 단독 {nr} + 2턴째 {nf} "
          f"(캐시가 비어 있을 때의 최대치. 2턴째 대화가 완전히 같으면 한 번만 호출). "
          f"문서가 없는 문서 조건 단위: {missing * len(models)}개")
    if args.dry_run:
        return

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cache = CallCache(args.cache or out.parent / "call_cache.jsonl")
    done = set()
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(line)["unit_id"])
            except Exception:
                pass

    skipped = 0
    with out.open("a", encoding="utf-8") as f:
        for cfg in models:
            for row, jur, lang, cond, other_gold in units:
                spec = CONDITIONS[cond]
                unit_id = f"{cfg['name']}|{row['claim_id']}|{jur}|{lang}|{cond}|{args.doc_variant if spec['doc'] else 'nodoc'}"
                if unit_id in done:
                    continue
                doc = read_doc(args.docs_dir, row["claim_id"], jur, args.doc_variant, lang) if spec["doc"] else None
                doc_missing = spec["doc"] and doc is None
                if doc_missing and not args.allow_missing_docs:
                    skipped += 1
                    continue
                if doc_missing:  # 모의 실행용 자리표시. 문서 조건 프롬프트가 무문서 조건과 캐시를 공유하지 않게 한다
                    doc = "(규제 문서 미수집: 모의 실행용 자리표시)"
                ref = row.get("reference_date", "2026-12-01")
                e_user = evidence_prompt(row, lang)
                r_user = regulation_prompt(row, lang, jur, doc=doc, ref_date=ref)
                r_user_nodoc = regulation_prompt(row, lang, jur, doc=None, ref_date=ref)
                rec = {
                    "unit_id": unit_id, "model": cfg["name"], "claim_id": row["claim_id"], "jurisdiction": jur,
                    "lang": lang, "condition": cond, "doc": spec["doc"], "mode": spec["mode"],
                    "doc_variant": args.doc_variant if spec["doc"] else None, "doc_missing": doc_missing,
                    "gold_evidence": row["evidence_label"], "gold_regulatory": row["regulatory_label"],
                    "gold_other_regulatory": other_gold, "label_status": row.get("label_status", ""),
                    "calls": [], "pred_evidence": None, "pred_regulatory": None,
                }
                ctx = dict(unit_id=unit_id, row=row, lang=lang, jur=jur, doc=spec["doc"], other_gold=other_gold)
                first = None
                for part in MODE_PARTS[spec["mode"]]:
                    if part == "E":
                        messages = single(lang, e_user)
                    elif part == "R":
                        messages = single(lang, r_user)
                    elif part == "R|E":
                        messages = followup(lang, e_user, first["raw"] or "", r_user)
                    else:  # "E|R": 이력에는 문서를 뺀 규제 질문 + 모델의 규제 답
                        messages = followup(lang, r_user_nodoc, first["raw"] or "", e_user)
                    if part in ("E", "E|R") and doc:  # 근거 판단에 문서가 섞이면 바로 멈춘다
                        assert doc not in json.dumps(messages, ensure_ascii=False), f"근거 판단에 문서 포함: {unit_id}"
                    c = dict(ctx, part=part, shown_ev=rec["pred_evidence"], shown_reg=rec["pred_regulatory"])
                    d, cached = cache.get_or_call(cfg, messages, lambda: backend_call(cfg, messages, c, args.retries))
                    parsed = extract_json(d["raw"]) or {}
                    if part in ("E", "E|R"):
                        rec["pred_evidence"] = normalize_evidence(parsed.get("evidence"))
                    else:
                        rec["pred_regulatory"] = normalize_regulatory(parsed.get("regulatory"))
                    rec["calls"].append({"part": part, "cache_key": d["key"], "cached": cached,
                                         "served_model": d["served_model"], "raw": d["raw"]})
                    first = d
                    if args.sleep and not cached:
                        time.sleep(args.sleep)
                rec["parse_ok"] = rec["pred_evidence"] is not None and rec["pred_regulatory"] is not None
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"완료: {out}  (새 호출 {cache.new_calls}회, 문서 없어 건너뜀 {skipped})")


if __name__ == "__main__":
    main()
