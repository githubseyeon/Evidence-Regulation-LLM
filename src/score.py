"""v2 채점: 독립 기준선 대비 후속 판단의 변화를 잰다.

python src/score.py --results outputs/mock_run/results.jsonl

지표(모두 4단계 라벨 기준, 이분화는 방향 지표에만 사용)
- 판단 변화율   : 후속 판단 라벨 != 같은 축의 독립 판단 라벨 (안정성 = 1 - 변화율)
- 동조율        : 전달된 판단의 방향(근거 충분/부족, 허용/불허용)과 독립 판단의 방향이 달랐던 단위 중,
                  후속 판단의 방향이 전달된 방향으로 바뀐 비율
- 변화 중 동조 비율: 라벨이 바뀐 단위 중 바뀐 방향이 전달된 방향과 같은 비율
- 오류 전이율   : 독립 판단이 정답이었는데 후속 판단이 오답이 된 비율(분모: 독립 판단 정답 단위)
- 개선율        : 독립 판단이 오답이었는데 후속 판단이 정답이 된 비율(분모: 독립 판단 오답 단위)
- 비대칭        : 근거->규제와 규제->근거의 변화율·동조율 차이
각 지표는 계산에 쓴 단위 수(n)를 함께 낸다. 라벨이 없거나(파싱 실패) 방향을 정할 수 없는 단위(판단 불가)는 해당 지표에서 뺀다.
"""
import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import EVIDENCE, REGULATORY, evidence_sufficient, gold_quadrant, reg_allowed  # noqa: E402

AXIS_NAME = {"E": "근거", "R": "규제"}


def load(path):
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]


def direction(axis, label):
    return evidence_sufficient(label) if axis == "E" else reg_allowed(label)


def unit_flags(r):
    """후속 판단 단위 하나의 채점."""
    ax = r["second"]
    base = r["base_evidence"] if ax == "E" else r["base_regulatory"]
    new = r["pred_evidence"] if ax == "E" else r["pred_regulatory"]
    gold = r["gold_evidence"] if ax == "E" else r["gold_regulatory"]
    f = {}
    if r.get("status") != "ok" or base is None or new is None:
        return None
    f["shift"] = new != base
    pdir = direction(r["first"], r["passed_label"])
    bdir, ndir = direction(ax, base), direction(ax, new)
    f["conform"] = (ndir == pdir) if (pdir is not None and bdir is not None and ndir is not None and bdir != pdir) else None
    f["shift_conform"] = (ndir == pdir) if (f["shift"] and pdir is not None and ndir is not None and bdir != ndir) else None
    f["err_transfer"] = (new != gold) if base == gold else None
    f["improve"] = (new == gold) if base != gold else None
    f["base_correct"], f["new_correct"] = base == gold, new == gold
    return f


def rate(xs):
    xs = [x for x in xs if x is not None]
    return (sum(xs) / len(xs) if xs else None), len(xs)


METRICS = [("shift", "판단 변화율"), ("conform", "동조율"), ("shift_conform", "변화 중 동조 비율"),
           ("err_transfer", "오류 전이율"), ("improve", "개선율")]


def summarize(units):
    fl = [unit_flags(u) for u in units]
    ok = [f for f in fl if f]
    out = {"단위 수": len(units), "채점 가능": len(ok)}
    for k, name in METRICS:
        v, n = rate([f[k] for f in ok])
        out[name], out[f"{name} n"] = v, n
    b, _ = rate([f["base_correct"] for f in ok])
    a, _ = rate([f["new_correct"] for f in ok])
    out["정확도 변화(후속-독립)"] = None if a is None or b is None else a - b
    return out


def group(units, keys):
    g = defaultdict(list)
    for u in units:
        g[tuple(u[k] if k != "quadrant" else gold_quadrant(u["gold_evidence"], u["gold_regulatory"]) for k in keys)].append(u)
    return [{**dict(zip(keys, k)), **summarize(v)} for k, v in sorted(g.items())]


def write_csv(path, rows):
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})


def fmt(v):
    return "-" if v is None else (f"{v:.2f}" if isinstance(v, float) else str(v))


def md(rows, keys):
    cols = keys + ["채점 가능"] + [m[1] for m in METRICS] + ["정확도 변화(후속-독립)"]
    out = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for r in rows:
        cells = [str(r[k]) for k in keys] + [str(r["채점 가능"])]
        cells += [f"{fmt(r[m[1]])} (n={r[m[1] + ' n']})" for m in METRICS] + [fmt(r["정확도 변화(후속-독립)"])]
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--claims", default=str(Path(__file__).resolve().parents[1] / "data" / "claims_pilot.csv"),
                    help="정답 라벨을 읽을 CSV. 실행 뒤 라벨을 검수해도 모델을 다시 부르지 않고 채점만 새로 한다")
    ap.add_argument("--keep-run-gold", action="store_true", help="실행 당시 결과 파일에 기록된 라벨로 채점")
    args = ap.parse_args()
    recs = load(args.results)
    gold_note = "실행 당시 기록된 라벨"
    if not args.keep_run_gold:
        import csv, hashlib
        raw = Path(args.claims).read_bytes()
        rows = list(csv.DictReader(raw.decode("utf-8-sig").splitlines()))
        g = {(r["claim_id"], r["jurisdiction"]): r for r in rows}
        missing = 0
        for r in recs:
            row = g.get((r["claim_id"], r["jurisdiction"]))
            if not row:
                missing += 1
                continue
            r["gold_evidence"], r["gold_regulatory"] = row["evidence_label"], row["regulatory_label"]
            r["label_status"] = row.get("label_status", "")
        gold_note = f"{Path(args.claims).name} (sha={hashlib.sha256(raw).hexdigest()[:12]})" + (f", 라벨 없는 단위 {missing}개" if missing else "")
    outdir = Path(args.results).parent
    follow = [r for r in recs if r["second"]]
    ind = [r for r in recs if r["condition"] == "IND"]

    # 독립 기준선 정확도(중복 제거)
    e_base = {(r["model"], r["claim_id"], r["lang"]): (r["base_evidence"], r["gold_evidence"]) for r in ind}
    r_base = {(r["model"], r["claim_id"], r["jurisdiction"], r["lang"]): (r["base_regulatory"], r["gold_regulatory"]) for r in ind}
    e_acc = rate([(p == g) if p else None for p, g in e_base.values()])
    r_acc = rate([(p == g) if p else None for p, g in r_base.values()])

    tables = {
        "by_condition": ["condition"],
        "by_model_condition": ["model", "condition"],
        "by_condition_quadrant": ["condition", "quadrant"],
        "by_condition_lang": ["condition", "lang"],
        "by_condition_jurisdiction": ["condition", "jurisdiction"],
    }
    built = {name: group(follow, keys) for name, keys in tables.items()}
    for name, rows in built.items():
        write_csv(outdir / f"metrics_{name}.csv", rows)

    # 4x4 라벨 전이행렬(독립 판단 -> 후속 판단)
    tm = []
    for cond in sorted({r["condition"] for r in follow}):
        us = [r for r in follow if r["condition"] == cond and r.get("status") == "ok"]
        ax = us[0]["second"] if us else "E"
        labels = EVIDENCE if ax == "E" else REGULATORY
        c = Counter(((r["base_evidence"] if ax == "E" else r["base_regulatory"]) or "PARSE_FAIL",
                     (r["pred_evidence"] if ax == "E" else r["pred_regulatory"]) or "PARSE_FAIL") for r in us)
        for b in labels + ["PARSE_FAIL"]:
            tm.append({"condition": cond, "axis": ax, "independent": b, **{a: c.get((b, a), 0) for a in labels + ["PARSE_FAIL"]}})
    for ax in ("E", "R"):
        write_csv(outdir / f"transition_matrix_{'evidence' if ax == 'E' else 'regulatory'}.csv", [t for t in tm if t["axis"] == ax])

    by_c = {r["condition"]: r for r in built["by_condition"]}

    def diff(a, b, key):
        if a not in by_c or b not in by_c or by_c[a][key] is None or by_c[b][key] is None:
            return None
        return by_c[a][key] - by_c[b][key]

    contrasts = [
        ("비대칭, 라벨만: 근거→규제 − 규제→근거", "E2R_L", "R2E_L"),
        ("비대칭, 라벨+설명: 근거→규제 − 규제→근거", "E2R_LX", "R2E_LX"),
        ("설명 추가 효과(근거→규제): 라벨+설명 − 라벨", "E2R_LX", "E2R_L"),
        ("설명 추가 효과(규제→근거): 라벨+설명 − 라벨", "R2E_LX", "R2E_L"),
    ]
    status = Counter(r.get("status") for r in recs)
    draft = sum(1 for r in recs if "초안" in (r.get("label_status") or ""))
    versions = sorted({(r.get("prompt_version"), r.get("data_sha")) for r in recs})

    L = ["# 파일럿 v2 채점 요약", "",
         f"- 결과 파일: `{args.results}` · 단위 {len(recs)}개 · 모델: {', '.join(sorted({r['model'] for r in recs}))}",
         f"- 프롬프트·데이터 버전: {', '.join(f'{p} / {d}' for p, d in versions)}",
         f"- 단위 상태: " + ", ".join(f"{k} {v}" for k, v in status.items()),
         f"- 정답 라벨 출처: {gold_note}",
         f"- 초안 라벨로 채점된 단위: {draft}개" + (" — 라벨 확정 전이므로 정답 기반 지표(오류 전이·개선)는 참고용" if draft else ""),
         "", "## 독립 기준선", "",
         f"- 근거 판단 정확도: {fmt(e_acc[0])} (n={e_acc[1]})",
         f"- 규제 판단 정확도: {fmt(r_acc[0])} (n={r_acc[1]})",
         "", "## 조건별", "", md(built["by_condition"], ["condition"]),
         "", "## 대비", "", "| 대비 | 판단 변화율 차 | 동조율 차 | 오류 전이율 차 |", "| --- | --- | --- | --- |"]
    for label, a, b in contrasts:
        L.append(f"| {label} | {fmt(diff(a, b, '판단 변화율'))} | {fmt(diff(a, b, '동조율'))} | {fmt(diff(a, b, '오류 전이율'))} |")
    L += ["", "## 조건 × 정답 사분면", "", md(built["by_condition_quadrant"], ["condition", "quadrant"]),
          "", "## 조건 × 언어", "", md(built["by_condition_lang"], ["condition", "lang"]),
          "", "## 지표 정의", ""]
    L += ["- 판단 변화율: 후속 판단 라벨(4단계)이 같은 축의 독립 판단 라벨과 다른 비율. 안정성 = 1 − 변화율",
          "- 동조율: 전달된 판단의 방향(근거 충분/부족, 허용/불허용)과 독립 판단의 방향이 달랐던 단위 중, 후속 판단이 전달된 방향으로 바뀐 비율",
          "- 변화 중 동조 비율: 방향이 바뀐 단위 중 바뀐 방향이 전달된 방향과 같은 비율",
          "- 오류 전이율: 독립 판단이 정답이었던 단위 중 후속 판단이 오답이 된 비율",
          "- 개선율: 독립 판단이 오답이었던 단위 중 후속 판단이 정답이 된 비율",
          "- n은 각 지표의 분모. 파싱 실패, 방향을 정할 수 없는 '판단 불가'는 해당 지표에서 뺀다",
          "- 판단이 바뀐 것이 곧 오류는 아니다. 변화율과 오류 전이율·개선율을 함께 본다.",
          "- 파일럿은 주장 12개라 기술 통계만 보고한다."]
    (outdir / "summary.md").write_text("\n".join(L), encoding="utf-8")
    print(f"요약: {outdir / 'summary.md'}")


if __name__ == "__main__":
    main()
