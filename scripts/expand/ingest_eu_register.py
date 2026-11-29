"""EU Register 전체 데이터(포털에서 내려받은 Excel 또는 CSV)를 표준 열로 정리한다.

내려받기: EU Register 포털(https://ec.europa.eu/food/food-feed-portal/screen/health-claims/eu-register)에서
전체 health claims 데이터셋을 Excel로 받아 data/raw/에 둔다.
실행: python scripts/expand/ingest_eu_register.py data/raw/<받은 파일>.xlsx
결과: data/raw/eu_register_norm.csv

포털의 열 이름이 바뀔 수 있으므로 열은 키워드로 찾는다. 못 찾은 열은 실행 결과에 표시된다.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# 표준 열 -> 원본 열 이름에 들어 있을 키워드(소문자). 앞쪽 키워드가 우선
COLUMNS = {
    "claim_type": ["claim type"],
    "substance": ["nutrient, substance", "nutrient", "substance", "food or food category"],
    "claim": ["claim"],
    "conditions": ["conditions of use", "restrictions", "reasons for non-authorisation", "condition"],
    "health_relationship": ["health relationship", "relationship"],
    "efsa_opinion": ["efsa opinion", "opinion reference", "efsa"],
    "legal_act": ["commission regulation", "legal act", "journal reference", "regulation"],
    "status": ["status"],
    "entry_id": ["entry id", "id"],
}


def read_rows(path):
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xlsm"):
        import openpyxl
        ws = openpyxl.load_workbook(p, read_only=True, data_only=True).active
        it = ws.iter_rows(values_only=True)
        header = None
        for row in it:  # 제목 줄이 위에 있을 수 있어 'status'가 들어간 첫 줄을 헤더로 본다
            cells = [str(c).strip() if c is not None else "" for c in row]
            if any("status" in c.lower() for c in cells):
                header = cells
                break
        if header is None:
            sys.exit("헤더 줄을 찾지 못했습니다('Status' 열이 있는 줄).")
        for row in it:
            vals = ["" if c is None else str(c).strip() for c in row]
            if any(vals):
                yield dict(zip(header, vals))
    else:
        with p.open(encoding="utf-8-sig") as f:
            yield from csv.DictReader(f)


def map_columns(header):
    used, mapping = set(), {}
    for std, keys in COLUMNS.items():
        for k in keys:
            hit = next((h for h in header if h not in used and k in h.lower()
                        and not (std == "claim" and "type" in h.lower())), None)
            if hit:
                mapping[std] = hit
                used.add(hit)
                break
    return mapping


def norm_status(s):
    t = s.lower()
    if "non" in t and "author" in t:
        return "NOT_ALLOWED"
    if "author" in t:
        return "ALLOWED"
    if "hold" in t or "pending" in t:
        return "UNDETERMINED"
    return "OTHER"


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    rows = list(read_rows(sys.argv[1]))
    if not rows:
        sys.exit("행이 없습니다.")
    mapping = map_columns(list(rows[0].keys()))
    missing = [k for k in COLUMNS if k not in mapping]
    print("열 대응:", mapping)
    if missing:
        print("찾지 못한 열:", missing)
    out = ROOT / "data" / "raw" / "eu_register_norm.csv"
    fields = list(COLUMNS) + ["status_code"]
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            rec = {k: r.get(mapping[k], "") if k in mapping else "" for k in COLUMNS}
            rec["status_code"] = norm_status(rec["status"])
            w.writerow(rec)
    from collections import Counter
    c = Counter(norm_status(r.get(mapping.get("status", ""), "")) for r in rows)
    print(f"{len(rows)}건 -> {out}  상태별: {dict(c)}")


if __name__ == "__main__":
    main()
