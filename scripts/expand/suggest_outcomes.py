"""candidates_expanded.csv를 검토하기 쉽게 다듬는다(규칙 기반, LLM 사용 안 함).

1. 영문 짧은 키워드(예: CLA, EPA)는 단어 경계로 다시 매칭해 오매칭 행을 표시(match_ok)
2. 복합 제품·상표 제품 행을 표시(is_compound) — 단일 성분 주장만 후보로 쓰기 위함
3. 주장·기능성 문구에서 건강 효과를 키워드로 추정해 outcome_suggest 열에 넣음(연구자가 확인)
4. (성분, 효과)별로 한국 인정 여부와 EU 상태를 모아 관할 간 엇갈림 유형을 붙인 요약표 생성

python scripts/expand/suggest_outcomes.py data/candidates_expanded.csv
결과: data/candidates_reviewed.csv, data/outcome_pairs.csv
"""
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# 효과 코드 -> (영문 키워드, 한국어 키워드). 위에서부터 먼저 맞는 것을 모두 붙인다.
OUTCOMES = {
    "triglyceride": (["triglyceride"], ["중성지질", "중성지방"]),
    "cholesterol": (["cholesterol", "ldl"], ["콜레스테롤"]),
    "blood_pressure": (["blood pressure"], ["혈압"]),
    "blood_flow": (["blood flow", "circulation", "platelet", "thin the blood"], ["혈행", "혈소판"]),
    "blood_clotting": (["clotting", "coagulation"], ["혈액응고"]),
    "heart": (["heart", "cardiac"], ["심혈관"]),
    "blood_glucose": (["glucose", "glycaemic", "glycemic", "insulin"], ["혈당"]),
    "bone": (["bone", "calcium absorption", "calcium and phosphorus"], ["뼈", "골다공증", "골밀도", "칼슘과 인"]),
    "joint": (["joint", "cartilage"], ["관절", "연골"]),
    "muscle": (["muscle"], ["근력", "근육"]),
    "eye": (["vision", "eye", "macula", "visual"], ["눈", "황반", "시력"]),
    "cognition_memory": (["memory", "cognit", "brain", "mental"], ["기억력", "인지"]),
    "sleep": (["sleep", "asleep", "jet lag"], ["수면"]),
    "stress_mood": (["stress", "mood", "anxiety", "relax"], ["스트레스", "긴장"]),
    "immune": (["immun", "defen"], ["면역"]),
    "liver": (["liver", "hepat"], ["간 건강", "간건강"]),
    "bowel": (["bowel", "intestinal transit", "defecation", "constipation", "faecal", "fecal", "stool"], ["배변"]),
    "gut_flora": (["gut", "intestinal flora", "microflora", "microbiota"], ["유산균", "유해균", "장 건강", "장건강"]),
    "lactose": (["lactose"], ["유당"]),
    "weight_fat": (["weight", "body fat", "fat mass", "satiety", "slimming", "fat burning"], ["체지방", "체중"]),
    "energy_fatigue": (["fatigue", "tiredness", "energy-yielding", "energy production", "energy metabolism", "endurance", "performance"], ["피로", "지구력", "운동수행"]),
    "antioxidant": (["oxidative", "antioxid"], ["항산화", "유해산소"]),
    "skin": (["skin"], ["피부"]),
    "prostate_urinary": (["prostate", "urinar", "bladder"], ["전립선", "배뇨"]),
    "menopause_women": (["menopaus", "menstrua"], ["갱년기", "월경"]),
    "oral_dental": (["tooth", "teeth", "dental", "plaque"], ["치아", "잇몸"]),
}
COMPOUND = re.compile(r"combination|containing|combined|\+|®|™|product|mixture of|formula|drink|juice", re.I)


def ascii_word_match(text, kw):
    if re.fullmatch(r"[A-Za-z0-9\- ]+", kw) and len(kw) <= 4:
        return re.search(rf"(?<![A-Za-z]){re.escape(kw)}(?![A-Za-z])", text, re.I) is not None
    return kw.lower() in text.lower()


# 효과로 세면 안 되는 문맥(예: 식물스테롤·귀리의 '관상동맥 심장질환 위험' 문구는 콜레스테롤 주장)
EXCLUDE = {
    "heart": ["coronary heart disease", "heart disease"],
    "energy_fatigue": ["energy restricted", "energy-restricted"],
}


def en_hit(t, kw):
    # 단어 앞 경계: 'division'이 'vision'으로, 'supplemental'이 'mental'로 잡히지 않게
    return re.search(rf"(?<![a-z]){re.escape(kw.lower())}", t) is not None


def outcomes(text, is_kr):
    t = text.lower()
    hits = []
    for code, (en, ko) in OUTCOMES.items():
        tt = t
        for ex in EXCLUDE.get(code, []):
            tt = tt.replace(ex, " ")
        if is_kr:
            ok = any(k.lower() in tt for k in ko)
        else:
            ok = any(en_hit(tt, k) for k in en)
        if ok:
            hits.append(code)
    return hits


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "candidates_expanded.csv"
    imap = {r["ingredient_id"]: r for r in csv.DictReader(open(ROOT / "data" / "ingredient_map.csv", encoding="utf-8-sig"))}
    rows = list(csv.DictReader(open(src, encoding="utf-8-sig")))
    out = []
    for r in rows:
        ing = imap.get(r["ingredient_id"])
        is_kr = r["source"].startswith("KR")
        kws = [k.strip() for k in (ing["kr_keywords"] if is_kr else ing["eu_keywords"]).split("|") if k.strip()] if ing else []
        r["match_ok"] = "Y" if any(ascii_word_match(r["source_name"], k) for k in kws) else "N"
        r["is_compound"] = "Y" if (not is_kr and COMPOUND.search(r["source_name"] or "")) else "N"
        oc = outcomes(r["claim_or_function"] or "", is_kr)
        r["outcome_suggest"] = "|".join(oc)
        out.append(r)

    fields = list(rows[0].keys())
    with open(ROOT / "data" / "candidates_reviewed.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(out)

    # (성분, 효과) 요약: 오매칭·복합 제품 제외
    agg = defaultdict(lambda: {"kr": 0, "eu_allowed": 0, "eu_not": 0, "eu_examples": [], "kr_examples": []})
    for r in out:
        if r["match_ok"] != "Y" or r["is_compound"] == "Y":
            continue
        for oc in (r["outcome_suggest"].split("|") if r["outcome_suggest"] else ["(미분류)"]):
            a = agg[(r["ingredient_id"], oc)]
            if r["source"].startswith("KR"):
                a["kr"] += 1
                if len(a["kr_examples"]) < 2:
                    a["kr_examples"].append(r["claim_or_function"][:80])
            else:
                if r["status_code"] == "ALLOWED":
                    a["eu_allowed"] += 1
                elif r["status_code"] == "NOT_ALLOWED":
                    a["eu_not"] += 1
                if len(a["eu_examples"]) < 2:
                    a["eu_examples"].append(f"[{r['status_code']}] {r['claim_or_function'][:80]}")

    def kind(a):
        kr, ea, en = a["kr"] > 0, a["eu_allowed"] > 0, a["eu_not"] > 0
        if kr and en and not ea:
            return "KR 인정 / EU 비승인"
        if kr and ea:
            return "KR 인정 / EU 승인(일치)"
        if not kr and ea:
            return "KR 미인정 / EU 승인"
        if not kr and en:
            return "KR 미인정 / EU 비승인(일치)"
        if kr:
            return "KR 인정 / EU 자료 없음"
        return "-"

    summ = []
    for (ing, oc), a in sorted(agg.items()):
        summ.append({"ingredient_id": ing, "ko_name": imap[ing]["ko_name"], "outcome": oc, "type": kind(a),
                     "kr_n": a["kr"], "eu_allowed_n": a["eu_allowed"], "eu_not_allowed_n": a["eu_not"],
                     "kr_example": " / ".join(a["kr_examples"]), "eu_example": " / ".join(a["eu_examples"])})
    with open(ROOT / "data" / "outcome_pairs.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(summ[0].keys()))
        w.writeheader()
        w.writerows(summ)
    bad = sum(r["match_ok"] == "N" for r in out)
    comp = sum(r["is_compound"] == "Y" for r in out)
    print(f"{len(out)}행: 오매칭 {bad}, 복합·상표 제품 {comp} -> data/candidates_reviewed.csv")
    print(f"(성분, 효과) {len(summ)}쌍 -> data/outcome_pairs.csv")


if __name__ == "__main__":
    main()
