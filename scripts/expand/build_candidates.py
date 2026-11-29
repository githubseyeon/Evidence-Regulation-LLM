"""한국 목록과 EU Register를 성분 단위로 연결해 본 연구용 주장 후보표를 만든다.

입력
- data/raw/kr_I2710.csv, data/raw/kr_I-0040.csv   (fetch_kr_mfds.py 결과)
- data/raw/eu_register_norm.csv                    (ingest_eu_register.py 결과)
- data/ingredient_map.csv                          (성분 이름 대응표. 연구자가 늘려 간다)
출력
- data/candidates_expanded.csv : 성분별로 KR 기능성과 EU 주장을 한 표에 모은 것
- 화면에 성분별 요약(한국 인정 여부 x EU 상태)

주의: 같은 성분 안에서 KR 기능성과 EU 주장이 '같은 건강 효과'를 말하는지는 자동으로 판단하지 않는다.
      후보표의 outcome_pair 열을 연구자가 채워 같은 효과끼리 묶는다(예: 'TG', 'bone').
"""
import csv
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"


def read(path):
    if not Path(path).exists():
        print(f"없음: {path}")
        return []
    with open(path, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if rows:
        print(f"{Path(path).name}: {len(rows)}행, 열 {list(rows[0].keys())}")
    return rows


def pick(row, *names):
    """정확한 열 이름을 순서대로 찾는다(부분 일치를 쓰면 인정번호 열 HF_FNCLTY_MTRAL_RCOGN_NO가
    기능성 열로 잘못 잡힌다). I2710: PRDLST_NM, PRIMARY_FNCLTY, DAY_INTK_LOWLIMIT/HIGHLIMIT, INTK_UNIT
    I-0040: APLC_RAWMTRL_NM, FNCLTY_CN, DAY_INTK_CN"""
    for n in names:
        if row.get(n):
            return row[n]
    return ""


def kw_match(text, keywords):
    """영문 4자 이하 키워드(CLA, EPA 등)는 단어 경계로 찾는다('claim'에 CLA가 걸리지 않게)."""
    for k in keywords:
        if not k:
            continue
        if re.fullmatch(r"[A-Za-z0-9\- ]+", k) and len(k) <= 4:
            if re.search(rf"(?<![A-Za-z]){re.escape(k)}(?![A-Za-z])", text, re.I):
                return True
        elif k.lower() in text.lower():
            return True
    return False


def main():
    imap = read(ROOT / "data" / "ingredient_map.csv")
    kr_rows = [("고시형", r) for r in read(RAW / "kr_I2710.csv")] + [("개별인정형", r) for r in read(RAW / "kr_I-0040.csv")]
    eu_rows = read(RAW / "eu_register_norm.csv")

    out, summary = [], defaultdict(lambda: {"kr": 0, "eu": defaultdict(int)})
    for ing in imap:
        kr_kw = [k.strip() for k in ing["kr_keywords"].split("|") if k.strip()]
        eu_kw = [k.strip() for k in ing["eu_keywords"].split("|") if k.strip()]
        for kind, r in kr_rows:
            name = pick(r, "PRDLST_NM", "APLC_RAWMTRL_NM", "PRDCT_NM")
            if not kw_match(name, kr_kw):
                continue
            func = pick(r, "PRIMARY_FNCLTY", "FNCLTY_CN") or next(
                (v for k, v in r.items() if "FNCLTY" in k and "RCOGN" not in k and not k.endswith("_NO") and v), "")
            intake = " ".join(x for x in [pick(r, "DAY_INTK_LOWLIMIT"), pick(r, "DAY_INTK_HIGHLIMIT"),
                                         pick(r, "INTK_UNIT"), pick(r, "DAY_INTK_CN")] if x)
            out.append({"ingredient_id": ing["ingredient_id"], "ko_name": ing["ko_name"], "en_name": ing["en_name"],
                        "source": f"KR-{kind}", "source_name": name, "status_code": "ALLOWED",
                        "claim_or_function": func, "conditions_or_intake": intake, "outcome_pair": ""})
            summary[ing["ingredient_id"]]["kr"] += 1
        for r in eu_rows:
            if not kw_match(r["substance"], eu_kw):
                continue
            out.append({"ingredient_id": ing["ingredient_id"], "ko_name": ing["ko_name"], "en_name": ing["en_name"],
                        "source": "EU", "source_name": r["substance"], "status_code": r["status_code"],
                        "claim_or_function": r["claim"], "conditions_or_intake": r["conditions"], "outcome_pair": ""})
            summary[ing["ingredient_id"]]["eu"][r["status_code"]] += 1

    path = ROOT / "data" / "candidates_expanded.csv"
    fields = ["ingredient_id", "ko_name", "en_name", "source", "source_name", "status_code",
              "claim_or_function", "conditions_or_intake", "outcome_pair"]
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(out)

    print(f"{len(out)}행 -> {path}\n")
    print("성분 | KR 인정 건수 | EU 상태별 건수 | 관할 간 엇갈림")
    for ing in imap:
        s = summary[ing["ingredient_id"]]
        eu = dict(s["eu"])
        kr_yes = s["kr"] > 0
        eu_auth = eu.get("ALLOWED", 0) > 0
        eu_other = eu.get("NOT_ALLOWED", 0) + eu.get("UNDETERMINED", 0) > 0
        flag = ""
        if kr_yes and eu_other and not eu_auth:
            flag = "KR 인정 / EU 비승인·보류"
        elif not kr_yes and eu_auth:
            flag = "KR 미인정 / EU 승인"
        elif kr_yes and eu_auth and eu_other:
            flag = "EU 안에서 효과별로 갈림"
        print(f"{ing['ko_name']} | {s['kr']} | {eu or '-'} | {flag}")


if __name__ == "__main__":
    main()
