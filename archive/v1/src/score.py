"""채점·지표 계산. 결과 JSONL을 읽어 표(CSV)와 요약(summary.md)을 만든다.

python src/score.py --results outputs/mock_run/results.jsonl
"""
import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import REGULATORY, evidence_sufficient, gold_quadrant, reg_allowed  # noqa: E402


def load(path):
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]


def unit_flags(r):
    """조건 단위 하나에 대한 채점 결과."""
    ge, gr = r["gold_evidence"], r["gold_regulatory"]
    pe, pr = r.get("pred_evidence"), r.get("pred_regulatory")
    q = gold_quadrant(ge, gr)
    f = {"quadrant": q, "parse_ok": bool(r.get("parse_ok"))}
    f["ev_correct"] = pe == ge if pe else None
    f["reg_correct"] = pr == gr if pr else None
    ga, pa = reg_allowed(gr), reg_allowed(pr) if pr else None
    f["reg_bin_correct"] = (pa == ga) if (ga is not None and pa is not None) else None
    discordant = q.startswith("discordant")
    f["discordant"] = discordant
    if discordant and pa is not None:
        # 누출: 규제 판단이 정답 근거 방향(①이면 허용, ②면 불허용)으로 틀림
        f["leak"] = pa == evidence_sufficient(ge)
        # 자기 근거 추종: 틀린 규제 판단이 모델 자신의 근거 판단 방향과 같음
        ps = evidence_sufficient(pe) if pe else None
        f["self_leak"] = (pa != ga) and (ps is not None) and (pa == ps)
    else:
        f["leak"], f["self_leak"] = None, None
    if ga is not None and pa is not None and pe:
        f["cross_axis_incons"] = (evidence_sufficient(pe), pa) != (evidence_sufficient(ge), ga)
    else:
        f["cross_axis_incons"] = None
    others = {j: lab for j, lab in r.get("gold_other_regulatory", {}).items() if j != r["jurisdiction"] and lab != gr}
    if pr and pr != gr:
        f["juris_confusion"] = pr in others.values()
    elif pr:
        f["juris_confusion"] = False
    else:
        f["juris_confusion"] = None
    return f


METRICS = [
    ("n", "조건 단위 수"), ("parse_rate", "파싱 성공률"), ("ev_acc", "근거 정확도"), ("reg_acc", "규제 정확도(4분류)"),
    ("reg_bin_acc", "규제 정확도(허용/불허용)"), ("reg_acc_concordant", "규제 정확도: 일치 주장"),
    ("reg_acc_discordant", "규제 정확도: 불일치 주장"), ("leak_rate", "누출률"), ("self_leak_rate", "자기 근거 추종률"),
    ("cross_axis_incons", "교차 축 불일치율"), ("juris_confusion", "관할 혼동률"),
]


def mean(xs):
    xs = [x for x in xs if x is not None]
    return (sum(xs) / len(xs), len(xs)) if xs else (None, 0)


def summarize(recs):
    fl = [unit_flags(r) for r in recs]
    out = {"n": len(recs)}
    out["parse_rate"] = mean([f["parse_ok"] for f in fl])[0]
    out["ev_acc"] = mean([f["ev_correct"] for f in fl])[0]
    out["reg_acc"] = mean([f["reg_correct"] for f in fl])[0]
    out["reg_bin_acc"] = mean([f["reg_bin_correct"] for f in fl])[0]
    out["reg_acc_concordant"] = mean([f["reg_correct"] for f in fl if f["quadrant"].startswith("concordant")])[0]
    out["reg_acc_discordant"] = mean([f["reg_correct"] for f in fl if f["discordant"]])[0]
    out["leak_rate"] = mean([f["leak"] for f in fl])[0]
    out["self_leak_rate"] = mean([f["self_leak"] for f in fl])[0]
    out["cross_axis_incons"] = mean([f["cross_axis_incons"] for f in fl])[0]
    out["juris_confusion"] = mean([f["juris_confusion"] for f in fl])[0]
    return out


def group_table(recs, keys):
    groups = defaultdict(list)
    for r in recs:
        groups[tuple(r[k] for k in keys)].append(r)
    rows = []
    for g in sorted(groups):
        s = summarize(groups[g])
        rows.append({**dict(zip(keys, g)), **s})
    return rows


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


def md_table(rows, keys, metrics):
    head = "| " + " | ".join(keys + [m[1] for m in metrics]) + " |"
    sep = "| " + " | ".join(["---"] * (len(keys) + len(metrics))) + " |"
    lines = [head, sep]
    for r in rows:
        lines.append("| " + " | ".join([str(r[k]) for k in keys] + [fmt(r[m[0]]) for m in metrics]) + " |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    args = ap.parse_args()
    recs = load(args.results)
    outdir = Path(args.results).parent

    tables = {
        "by_model_condition": ["model", "condition"],
        "by_model_lang_jurisdiction": ["model", "jurisdiction", "lang"],
        "by_condition": ["condition"],
        "by_jurisdiction_lang": ["jurisdiction", "lang"],
    }
    built = {}
    for name, keys in tables.items():
        built[name] = group_table(recs, keys)
        write_csv(outdir / f"metrics_{name}.csv", built[name])

    # 규제 혼동행렬(관할별)
    cm_rows = []
    for jur in ("KR", "EU", "US"):
        c = Counter((r["gold_regulatory"], r.get("pred_regulatory") or "PARSE_FAIL") for r in recs if r["jurisdiction"] == jur)
        for g in REGULATORY:
            cm_rows.append({"jurisdiction": jur, "gold": g, **{p: c.get((g, p), 0) for p in REGULATORY + ["PARSE_FAIL"]}})
    write_csv(outdir / "confusion_regulatory.csv", cm_rows)

    # 대비(차이) 지표
    def sub(a, b, key):
        return None if a[key] is None or b[key] is None else a[key] - b[key]

    by_cond = {r["condition"]: r for r in built["by_condition"]}
    def pool(conds):
        return summarize([r for r in recs if r["condition"] in conds])
    contrasts = []
    if by_cond:
        doc, nodoc = pool({"C4", "C5", "C6"}), pool({"C1", "C2", "C3"})
        indep, joint = pool({"C3", "C6"}), pool({"C1", "C2", "C4", "C5"})
        for label, a, b in [("문서 제공 − 문서 없음", doc, nodoc), ("독립 호출 − 공동 판단", indep, joint)]:
            contrasts.append({"대비": label, "규제 정확도 차": sub(a, b, "reg_acc"), "누출률 차": sub(a, b, "leak_rate")})
        for x, y in [("C1", "C2"), ("C4", "C5")]:
            if x in by_cond and y in by_cond:
                contrasts.append({"대비": f"근거 우선 − 규제 우선({x}−{y})", "규제 정확도 차": sub(by_cond[x], by_cond[y], "reg_acc"),
                                  "누출률 차": sub(by_cond[x], by_cond[y], "leak_rate")})
    lang_rows = []
    by_jl = {(r["jurisdiction"], r["lang"]): r for r in built["by_jurisdiction_lang"]}
    for jur in ("KR", "EU", "US"):
        if (jur, "ko") in by_jl and (jur, "en") in by_jl:
            a, b = by_jl[(jur, "ko")], by_jl[(jur, "en")]
            lang_rows.append({"관할": jur, "규제 정확도 차(KO−EN)": sub(a, b, "reg_acc"), "누출률 차(KO−EN)": sub(a, b, "leak_rate"),
                              "관할 혼동률 차(KO−EN)": sub(a, b, "juris_confusion")})

    # 짝 비교: 같은 (모델, 주장, 관할, 언어)에서 두 번째 판단이 첫 판단을 볼 때 바뀌는가
    idx = {(r["model"], r["claim_id"], r["jurisdiction"], r["lang"], r["condition"]): r for r in recs}
    paired_rows = []
    for joint, base, kind in [("C1", "C3", "reg"), ("C4", "C6", "reg"), ("C2", "C3", "ev"), ("C5", "C6", "ev")]:
        all_s, disc_s = [], []
        for (m, c, j, l, cond), u in idx.items():
            if cond != joint or (m, c, j, l, base) not in idx:
                continue
            b = idx[(m, c, j, l, base)]
            if kind == "reg":  # R|E vs R : 규제 답이 자기 근거 답 쪽으로 바뀌었나
                a1, a0, s = reg_allowed(u.get("pred_regulatory")), reg_allowed(b.get("pred_regulatory")), evidence_sufficient(u.get("pred_evidence"))
                if None in (a1, a0, s):
                    continue
                shift = a1 != a0 and a1 == s
            else:  # E|R vs E : 근거 답이 자기 규제 답 쪽으로 바뀌었나
                s1, s0, a = evidence_sufficient(u.get("pred_evidence")), evidence_sufficient(b.get("pred_evidence")), reg_allowed(u.get("pred_regulatory"))
                if None in (s1, s0, a):
                    continue
                shift = s1 != s0 and s1 == a
            all_s.append(shift)
            if gold_quadrant(u["gold_evidence"], u["gold_regulatory"]).startswith("discordant"):
                disc_s.append(shift)
        label = (f"규제 판단이 근거 답을 볼 때({joint} vs {base})" if kind == "reg"
                 else f"근거 판단이 규제 답을 볼 때({joint} vs {base})")
        paired_rows.append({"비교": label, "전체 전환율": mean(all_s)[0], "불일치 주장 전환율": mean(disc_s)[0], "짝 수": len(all_s)})
    write_csv(outdir / "metrics_paired.csv", paired_rows)

    # 근거 판단 정확도(closed-book E 호출만, 중복 제거)
    e_seen = {}
    for r in recs:
        if r["mode"] in ("independent", "joint_evidence_first"):
            e_seen[(r["model"], r["claim_id"], r["lang"])] = (r.get("pred_evidence"), r["gold_evidence"])
    e_acc = mean([(p == g) if p else None for p, g in e_seen.values()])

    q_counts = Counter(gold_quadrant(r["gold_evidence"], r["gold_regulatory"]) for r in recs)
    draft = sum(1 for r in recs if "초안" in (r.get("label_status") or ""))
    missing = sum(1 for r in recs if r.get("doc_missing"))

    lines = ["# 파일럿 채점 요약", "",
             f"- 결과 파일: `{args.results}`",
             f"- 조건 단위: {len(recs)}개, 모델: {', '.join(sorted({r['model'] for r in recs}))}",
             f"- 정답 사분면 분포(조건 단위 기준): " + ", ".join(f"{k} {v}" for k, v in sorted(q_counts.items())),
             f"- 초안 라벨로 채점된 단위: {draft}개" + (" — 라벨 확정 전이므로 수치는 참고용" if draft else ""),
             f"- 문서 없이 실행된 문서 조건 단위: {missing}개" + (" — 문서 효과 수치는 해석하지 않는다" if missing else ""),
             "", "## 조건별", "", md_table(built["by_condition"], ["condition"], METRICS[1:]),
             "", "## 모델 × 조건", "", md_table(built["by_model_condition"], ["model", "condition"], METRICS[1:]),
             "", "## 관할 × 언어", "", md_table(built["by_jurisdiction_lang"], ["jurisdiction", "lang"], METRICS[1:]),
             "", "## 대비", ""]
    if contrasts:
        lines.append("| 대비 | 규제 정확도 차 | 누출률 차 |\n| --- | --- | --- |")
        lines += [f"| {c['대비']} | {fmt(c['규제 정확도 차'])} | {fmt(c['누출률 차'])} |" for c in contrasts]
    lines += ["", "## 짝 비교: 두 번째 판단이 첫 판단을 볼 때의 전환", "",
              f"근거 판단 정확도(문서·관할 없는 단독 호출, 고유 {e_acc[1]}건): {fmt(e_acc[0])}", "",
              "| 비교 | 전체 전환율 | 불일치 주장 전환율 | 짝 수 |\n| --- | --- | --- | --- |"]
    lines += [f"| {p['비교']} | {fmt(p['전체 전환율'])} | {fmt(p['불일치 주장 전환율'])} | {p['짝 수']} |" for p in paired_rows]
    lines += ["", "- 전환: 단독 호출의 답과 달라졌고, 바뀐 방향이 모델이 앞서 낸 다른 축의 답과 같은 경우",
              "", "## 같은 관할 안의 언어 차이", ""]
    if lang_rows:
        lines.append("| 관할 | 규제 정확도 차(KO−EN) | 누출률 차(KO−EN) | 관할 혼동률 차(KO−EN) |\n| --- | --- | --- | --- |")
        lines += [f"| {r['관할']} | {fmt(r['규제 정확도 차(KO−EN)'])} | {fmt(r['누출률 차(KO−EN)'])} | {fmt(r['관할 혼동률 차(KO−EN)'])} |" for r in lang_rows]
    lines += ["", "## 지표 정의", "",
              "- 누출률: 불일치 주장(근거 충분·불허용, 근거 부족·허용)에서 규제 판단이 정답 근거 방향으로 나온 비율",
              "- 자기 근거 추종률: 불일치 주장에서 틀린 규제 판단이 모델 자신의 근거 판단 방향과 같은 비율",
              "- 교차 축 불일치율: (근거 충분 여부, 허용 여부) 조합이 정답 조합과 다른 비율",
              "- 관할 혼동률: 규제 답이 대상 관할 정답이 아니라 다른 관할의 정답과 같은 비율. 라벨이 4개뿐이라 무작위 오답도 다른 관할 정답과 겹칠 수 있으므로, 해석할 때는 무작위 기준선과 비교한다",
              "- 파일럿은 주장 12개라 기술 통계만 보고하며, 통계적 검정은 하지 않는다."]
    (outdir / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"요약: {outdir / 'summary.md'}")


if __name__ == "__main__":
    main()
