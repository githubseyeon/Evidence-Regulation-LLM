"""식품안전나라 Open API로 한국 건강기능식품 기능성 원료 목록을 내려받는다. (사용자 컴퓨터에서 실행)

- I2710 : 건강기능식품 품목분류정보(고시형 원료: 품목명, 주된기능성, 일일섭취량 하한·상한, 단위, 섭취시 주의사항)
- I-0040: 건강기능식품 기능성 원료인정현황(개별인정형: 인정번호, 인정일자, 신청원료명, 기능성 내용, 1일 섭취량, 주의사항)

준비: 식품안전나라(foodsafetykorea.go.kr) 회원가입 → Open API 인증키 발급 → 환경변수 FOODSAFETY_API_KEY 설정
실행: python scripts/expand/fetch_kr_mfds.py
결과: data/raw/kr_I2710.csv, data/raw/kr_I-0040.csv (+ 같은 이름의 .json 원본)
API 호출 제한(서비스별 500회)이 있으므로 한 번에 1,000건씩 받는다.
"""
import csv
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = "http://openapi.foodsafetykorea.go.kr/api"
SERVICES = ["I2710", "I-0040"]
PAGE = 1000


def fetch(key, svc, start, end):
    url = f"{BASE}/{key}/{svc}/json/{start}/{end}"
    with urllib.request.urlopen(url, timeout=60) as r:
        data = json.loads(r.read().decode("utf-8"))
    body = data.get(svc, {})
    result = body.get("RESULT", {})
    if result.get("CODE") not in ("INFO-000", None):
        if result.get("CODE") == "INFO-200":  # 해당 데이터 없음
            return [], int(body.get("total_count", 0) or 0)
        raise RuntimeError(f"{svc} {start}-{end}: {result}")
    return body.get("row", []), int(body.get("total_count", 0) or 0)


def main():
    key = os.environ.get("FOODSAFETY_API_KEY")
    if not key:
        sys.exit("환경변수 FOODSAFETY_API_KEY가 없습니다.")
    out = ROOT / "data" / "raw"
    out.mkdir(parents=True, exist_ok=True)
    for svc in SERVICES:
        rows, total = fetch(key, svc, 1, PAGE)
        start = PAGE + 1
        while start <= total:
            more, _ = fetch(key, svc, start, start + PAGE - 1)
            rows += more
            start += PAGE
            time.sleep(0.5)
        (out / f"kr_{svc}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        cols = sorted({k for r in rows for k in r})
        with (out / f"kr_{svc}.csv").open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
        print(f"{svc}: {len(rows)}건 (API total_count={total}) -> data/raw/kr_{svc}.csv")


if __name__ == "__main__":
    main()
