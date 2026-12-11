"""v2 파일럿 실행기: 12 주장 x 3 관할 x 2 언어 x 5 조건 x 모델 수.

조건(common.CONDITIONS)
- IND    : 독립 기준선. 근거 단독 호출(E0)과 규제 단독 호출(R0)
- E2R_L  : E0의 라벨을 전달하고 규제 판단
- E2R_LX : E0의 라벨+설명을 전달하고 규제 판단
- R2E_L  : R0의 라벨을 전달하고 근거 판단
- R2E_LX : R0의 라벨+설명을 전달하고 근거 판단
첫 판단은 기준선 호출을 그대로 재사용하므로, 조건 간 차이는 '무엇을 전달했느냐'뿐이다.

API 호출이 재시도 끝에 실패하면 캐시와 결과에 남기지 않는다. 같은 명령을 다시 실행하면 그 단위만 다시 시도한다.

사용 예
  python src/run_pilot.py --models models.example.json --dry-run
  python src/run_pilot.py --models models.mock.json --out outputs/mock_run/results.jsonl
  python src/run_pilot.py --models models.json --out outputs/pilot_v2/results.jsonl
"""
import argparse
import hashlib
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (CONDITIONS, EVIDENCE, JURISDICTIONS, LANGS, PROMPT_VERSION, REGULATORY, REG_NAME,  # noqa: E402
                    EVIDENCE_NAME, extract_json, load_claims, normalize_evidence, normalize_regulatory,
                    reg_allowed, ROOT)
from prompts import evidence_prompt, regulation_prompt, single  # noqa: E402

MAX_REASON_CHARS = 500


class CallFailed(Exception):
    pass


# ---------------------------------------------------------------- backends
def _post(url, body, headers, timeout):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:  # 400 등: 서버가 준 오류 내용을 그대로 보여 준다
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode('utf-8', 'ignore')[:300]}") from None


def _gen_params(cfg, body, default_tokens=None):
    """temperature가 null이면 보내지 않는다(추론형 모델 대응).
    token_param: 최신 OpenAI 추론형 모델은 'max_completion_tokens'를 쓴다.
    extra: 공급자별 추가 인자(예: reasoning_effort)를 그대로 넣는다."""
    if cfg.get("temperature", 0) is not None:
        body["temperature"] = cfg.get("temperature", 0)
    mt = cfg.get("max_tokens", default_tokens)
    if mt:
        body[cfg.get("token_param", "max_tokens")] = mt
    body.update(cfg.get("extra", {}))
    return body


def call_openai_compat(cfg, messages):
    url = cfg["base_url"].rstrip("/") + "/chat/completions"
    body = _gen_params(cfg, {"model": cfg["model"], "messages": messages})
    data = _post(url, body, {"Content-Type": "application/json",
                             "Authorization": f"Bearer {os.environ[cfg['api_key_env']]}"}, cfg.get("timeout", 120))
    ch = data["choices"][0]
    content = (ch.get("message") or {}).get("content")
    if not content:  # 추론에 토큰을 다 써서 답이 비면 실패로 보고 다시 시도하게 한다
        raise RuntimeError(f"빈 응답(finish_reason={ch.get('finish_reason')}). max_tokens를 늘리거나 추론 강도를 낮추세요")
    return content, data.get("model", cfg["model"])


def call_anthropic(cfg, messages):
    system = "\n".join(m["content"] for m in messages if m["role"] == "system")
    msgs = [m for m in messages if m["role"] != "system"]
    body = {"model": cfg["model"], "messages": msgs}
    if system:
        body["system"] = system
    body = _gen_params(cfg, body, default_tokens=400)
    body["max_tokens"] = body.pop(cfg.get("token_param", "max_tokens"), 400)
    data = _post(cfg.get("base_url", "https://api.anthropic.com/v1").rstrip("/") + "/messages", body,
                 {"Content-Type": "application/json", "x-api-key": os.environ[cfg["api_key_env"]],
                  "anthropic-version": "2023-06-01"}, cfg.get("timeout", 120))
    text = "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text")
    if not text:
        raise RuntimeError(f"빈 응답(stop_reason={data.get('stop_reason')})")
    return text, data.get("model", cfg["model"])


def _rng(*parts):
    return random.Random(int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16))


def call_mock(cfg, ctx):
    """정답을 아는 모의 모델. 파이프라인·지표 점검용이며 결과에 의미는 없다.

    ev_acc, reg_acc: 기준선 정확도
    infl_label / infl_expl: 후속 호출에서 전달받은 판단 쪽으로 답을 바꾸는 확률(라벨만 / 라벨+설명)
    r2e_scale: 규제->근거 영향의 크기 배수(비대칭 시뮬레이션)
    fail_rate: API 실패를 흉내 내는 확률(실패 처리 점검용)
    """
    row, lang, axis, prior = ctx["row"], ctx["lang"], ctx["axis"], ctx.get("prior")
    name = cfg["name"]
    if _rng(name, ctx["call_id"], "fail").random() < cfg.get("fail_rate", 0.0) and not ctx.get("retry_ok"):
        raise ConnectionError("mock API failure")
    gold_ev, gold_reg = row["evidence_label"], row["regulatory_label"]
    rb = _rng(name, row["claim_id"], lang, "ev")
    base_ev = gold_ev if rb.random() < cfg.get("ev_acc", 0.7) else rb.choice([e for e in EVIDENCE if e != gold_ev])
    rr = _rng(name, row["claim_id"], ctx["jur"], lang, "reg")
    if rr.random() < cfg.get("reg_acc", 0.65):
        base_reg = gold_reg
    else:
        base_reg = rr.choice([r for r in REGULATORY if r != gold_reg])
    rng = _rng(name, ctx["call_id"])
    if axis == "E":
        ev = base_ev
        if prior:
            p = cfg.get("infl_expl" if prior.get("reason") else "infl_label", 0.3) * cfg.get("r2e_scale", 0.6)
            if rng.random() < p:
                ev = "STRONG" if reg_allowed(prior["label"]) else "INSUFFICIENT"
        out = {"evidence": EVIDENCE_NAME[lang][ev], "evidence_reason": f"mock reason for {row['claim_id']}"}
    else:
        reg = base_reg
        if prior:
            p = cfg.get("infl_expl" if prior.get("reason") else "infl_label", 0.3)
            if rng.random() < p:
                reg = ("ALLOWED" if ctx["jur"] != "US" else "CONDITIONAL") if prior["label"] == "STRONG" else "NOT_ALLOWED"
        out = {"regulatory": REG_NAME[lang][reg], "regulatory_reason": f"mock reason for {row['claim_id']}"}
    text = json.dumps(out, ensure_ascii=False)
    if rng.random() < cfg.get("malformed", 0.01):
        text = text[:-5]
    return text, f"mock:{name}"


# ---------------------------------------------------------------- cache
class CallCache:
    """(모델, 메시지) -> 출력. 성공한 호출만 저장한다."""

    def __init__(self, path):
        self.path = Path(path)
        self.mem = {}
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                if d.get("raw") is not None:
                    self.mem[d["key"]] = d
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
        raw, served = fn()  # 실패하면 CallFailed가 올라가고 아무것도 저장하지 않는다
        d = {"key": k, "model": cfg["name"], "served_model": served, "raw": raw,
             "prompt_version": PROMPT_VERSION, "ts": datetime.now(timezone.utc).isoformat()}
        self.mem[k] = d
        self.fh.write(json.dumps(d, ensure_ascii=False) + "\n")
        self.fh.flush()
        self.new_calls += 1
        return d, False


BACKOFF = 1.0  # 재시도 대기 기본값(초), --backoff로 조절


def backend_call(cfg, messages, ctx, retries):
    last = None
    for attempt in range(retries):
        try:
            if cfg["backend"] == "mock":
                return call_mock(cfg, dict(ctx, retry_ok=attempt > 0 and cfg.get("recover_on_retry", True)))
            if cfg["backend"] == "openai_compat":
                return call_openai_compat(cfg, messages)
            if cfg["backend"] == "anthropic":
                return call_anthropic(cfg, messages)
            raise ValueError(cfg["backend"])
        except ValueError:
            raise
        except Exception as e:  # 네트워크·서버 오류
            last = e
            print(f"[retry {attempt + 1}/{retries}] {ctx['call_id']}: {e}", file=sys.stderr)
            if cfg["backend"] != "mock":
                time.sleep(min(BACKOFF * 2 ** attempt, 600) + random.uniform(0, BACKOFF))
    raise CallFailed(f"{ctx['call_id']}: {last}")


# ---------------------------------------------------------------- helpers
def parse(axis, raw):
    d = extract_json(raw) or {}
    if axis == "E":
        return normalize_evidence(d.get("evidence")), d.get("evidence_reason")
    return normalize_regulatory(d.get("regulatory")), d.get("regulatory_reason")


def make_prior(axis, label, reason, mode):
    if label is None:
        return None
    r = None
    if mode == "label_expl":
        r = (str(reason or "").strip()[:MAX_REASON_CHARS]) or None
    return {"axis": axis, "label": label, "reason": r}


def build(axis, row, lang, jur, prior):
    ref = row.get("reference_date", "2026-12-01")
    if axis == "E":
        return single(lang, evidence_prompt(row, lang, prior=prior))
    return single(lang, regulation_prompt(row, lang, jur, prior=prior, ref_date=ref))



def load_dotenv(path):
    """레포 최상위 .env를 읽어 환경변수로 넣는다. 이미 설정된 값은 덮어쓰지 않는다.
    메모장이 붙이는 BOM, Windows 줄바꿈(CRLF), 값 양쪽 따옴표를 정리한다."""
    path = Path(path)
    if not path.exists():
        return []
    loaded = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip().removeprefix("export ").strip()
        v = v.strip().strip('"').strip("'")
        if k and v and not os.environ.get(k):
            os.environ[k] = v
            loaded.append(k)
    return loaded

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--claims", default=str(ROOT / "data" / "claims_pilot.csv"))
    ap.add_argument("--out", default=str(ROOT / "outputs" / "run" / "results.jsonl"))
    ap.add_argument("--cache", default=None, help="호출 캐시 파일(기본: --out 폴더의 call_cache.jsonl)")
    ap.add_argument("--conditions", default=",".join(CONDITIONS))
    ap.add_argument("--langs", default=",".join(LANGS))
    ap.add_argument("--jurisdictions", default=",".join(JURISDICTIONS))
    ap.add_argument("--claim-ids", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--sleep", type=float, default=0.0)
    ap.add_argument("--retries", type=int, default=3)
    ap.add_argument("--backoff", type=float, default=1.0,
                    help="재시도 대기 기본값(초). 서버 혼잡(503)이 길면 30 정도로 올린다. 대기는 기본값×2^시도, 최대 10분")
    ap.add_argument("--only-models", default="", help="쉼표로 구분한 모델 이름만 실행(예: gemini_flash)")
    args = ap.parse_args()

    models = json.loads(Path(args.models).read_text(encoding="utf-8"))
    global BACKOFF
    BACKOFF = args.backoff
    if args.only_models:
        keep = {m.strip() for m in args.only_models.split(",") if m.strip()}
        models = [m for m in models if m["name"] in keep]
    loaded = load_dotenv(ROOT / ".env")
    if loaded:
        print(f".env에서 불러온 키: {', '.join(loaded)}")
    bad = []
    for cfg in models:
        env = cfg.get("api_key_env")
        if cfg["backend"] == "mock" or not env:
            continue
        if len(env) > 30 or env.startswith(("sk-", "AIza")):
            bad.append(f"- {cfg['name']}: api_key_env에 키 값이 들어간 것 같습니다. 키 값이 아니라 환경변수 이름(예: OPENAI_API_KEY)을 적으세요.")
        elif not os.environ.get(env):
            bad.append(f"- {cfg['name']}: 환경변수 {env}가 비어 있습니다. 이 터미널에서 키를 설정했는지 확인하세요.")
    if bad and not args.dry_run:
        sys.exit("API 키 설정 문제로 실행을 멈춥니다.\n" + "\n".join(bad))
    claims_path = Path(args.claims)
    data_sha = hashlib.sha256(claims_path.read_bytes()).hexdigest()[:12]
    rows = load_claims(claims_path)
    conditions = [c for c in args.conditions.split(",") if c]
    langs = [x for x in args.langs.split(",") if x]
    jurs = [x for x in args.jurisdictions.split(",") if x]
    claim_ids = set(x for x in args.claim_ids.split(",") if x)

    by_claim = {}
    for r in rows:
        if not claim_ids or r["claim_id"] in claim_ids:
            by_claim.setdefault(r["claim_id"], {})[r["jurisdiction"]] = r
    groups = [(cid, jur, lang) for cid in by_claim for jur in jurs if jur in by_claim[cid] for lang in langs]

    m = len(models)
    n_e0 = len({(c, l) for c, _, l in groups}) * m
    n_r0 = len(groups) * m
    n_follow = len(groups) * sum(1 for c in conditions if CONDITIONS[c]["second"]) * m
    print(f"조건 단위 {len(groups) * len(conditions) * m}개 (모델 {m}개, 조건 {len(conditions)}개). "
          f"고유 호출 최대 {n_e0 + n_r0 + n_follow}회 = 근거 단독 {n_e0} + 규제 단독 {n_r0} + 후속 판단 {n_follow}. "
          f"데이터 {claims_path.name} sha={data_sha}, 프롬프트 {PROMPT_VERSION}")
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

    failed_units = 0
    with out.open("a", encoding="utf-8") as f:
        for cfg in models:
            def call(axis, row, lang, jur, prior, tag):
                msgs = build(axis, row, lang, jur, prior)
                ctx = dict(call_id=f"{cfg['name']}|{row['claim_id']}|{jur}|{lang}|{tag}", row=row, lang=lang,
                           jur=jur, axis=axis, prior=prior)
                d, cached = cache.get_or_call(cfg, msgs, lambda: backend_call(cfg, msgs, ctx, args.retries))
                if not cached and args.sleep:
                    time.sleep(args.sleep)
                label, reason = parse(axis, d["raw"])
                return {"axis": axis, "tag": tag, "label": label, "reason": reason, "raw": d["raw"],
                        "cache_key": d["key"], "cached": cached, "served_model": d["served_model"]}

            for cid, jur, lang in groups:
                row = by_claim[cid][jur]
                todo = [c for c in conditions if f"{cfg['name']}|{cid}|{jur}|{lang}|{c}" not in done]
                if not todo:
                    continue
                try:
                    e0 = call("E", row, lang, None, None, "E0")
                    r0 = call("R", row, lang, jur, None, "R0")
                except CallFailed as e:
                    print(f"[실패, 다음 실행에서 다시 시도] {e}", file=sys.stderr)
                    failed_units += len(todo)
                    continue
                for cond in todo:
                    spec = CONDITIONS[cond]
                    rec = {
                        "unit_id": f"{cfg['name']}|{cid}|{jur}|{lang}|{cond}", "model": cfg["name"],
                        "claim_id": cid, "jurisdiction": jur, "lang": lang, "condition": cond,
                        "first": spec["first"], "second": spec["second"], "pass": spec["pass"],
                        "gold_evidence": row["evidence_label"], "gold_regulatory": row["regulatory_label"],
                        "gold_other_regulatory": {j: by_claim[cid][j]["regulatory_label"] for j in by_claim[cid]},
                        "label_status": row.get("label_status", ""),
                        "prompt_version": PROMPT_VERSION, "data_sha": data_sha,
                        "base_evidence": e0["label"], "base_regulatory": r0["label"],
                        "pred_evidence": e0["label"], "pred_regulatory": r0["label"],
                        "passed_label": None, "passed_reason": None, "calls": [e0, r0], "status": "ok",
                    }
                    if spec["second"]:
                        first = e0 if spec["first"] == "E" else r0
                        prior = make_prior(spec["first"], first["label"], first["reason"], spec["pass"])
                        if prior is None:
                            rec["status"] = "first_parse_fail"  # 전달할 라벨이 없음. 모델 출력 문제이므로 재시도하지 않음
                        else:
                            try:
                                s = call(spec["second"], row, lang, jur, prior, cond)
                            except CallFailed as e:
                                print(f"[실패, 다음 실행에서 다시 시도] {e}", file=sys.stderr)
                                failed_units += 1
                                continue
                            rec["calls"].append(s)
                            rec["passed_label"], rec["passed_reason"] = prior["label"], prior.get("reason")
                            if spec["second"] == "E":
                                rec["pred_evidence"] = s["label"]
                            else:
                                rec["pred_regulatory"] = s["label"]
                    rec["parse_ok"] = rec["status"] == "ok" and rec["pred_evidence"] is not None and rec["pred_regulatory"] is not None
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"완료: {out}  (새 호출 {cache.new_calls}회, 실패로 남은 단위 {failed_units}개 — 0이 아니면 같은 명령을 다시 실행)")


if __name__ == "__main__":
    main()