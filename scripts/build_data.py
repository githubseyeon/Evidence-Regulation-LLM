"""파일럿 데이터 초안(후보 20개, 선정 12개 × 3관할)을 CSV로 만든다.

라벨은 모두 '초안'이다. 연구자가 출처 원문과 대조해 확정한 뒤 label_status를
'확정'으로 바꾸고 verified_by/verified_date를 채운다.
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF_DATE = "2026-12-01"

ODS = "https://ods.od.nih.gov/factsheets/"
NCCIH = "https://www.nccih.nih.gov/health/"
EU_REG = "EU Register of nutrition and health claims (https://ec.europa.eu/food/food-feed-portal/screen/health-claims/eu-register)"
KR_STD = "건강기능식품의 기준 및 규격(식약처 고시), 개별 기준·규격"
US_SF = "FD&C Act 403(r)(6); 21 CFR 101.93 (구조·기능 강조표시: 근거 확보, 면책 문구, 출시 후 30일 내 FDA 통지)"
US_DISEASE = "21 CFR 101.93(g) (질병의 진단·치료·예방을 표방하는 주장은 식이보충제에 사용 불가)"

# claim 단위 정보 + 근거 라벨(관할과 무관)
CLAIMS = [
    dict(
        claim_id="OMEGA3_TG", ingredient_ko="오메가-3(EPA·DHA)", ingredient_en="Omega-3 (EPA and DHA)",
        dose="EPA+DHA 일 2 g 내외", health_outcome="혈중 중성지질", population="일반 성인",
        claim_ko="EPA와 DHA는 정상적인 혈중 중성지질 수준을 유지하는 데 도움을 준다.",
        claim_en="EPA and DHA help maintain normal blood triglyceride levels.",
        evidence_label="STRONG", evidence_source=ODS + "Omega3FattyAcids-HealthProfessional/",
        evidence_note="고용량(2~4 g)에서 중성지질 감소는 일관됨",
    ),
    dict(
        claim_id="CA_VITD_OSTEO", ingredient_ko="칼슘·비타민 D", ingredient_en="Calcium and vitamin D",
        dose="1일 칼슘 400 mg 이상 + 비타민 D 15 µg 이상", health_outcome="골다공증 위험", population="50세 이상 폐경 후 여성",
        claim_ko="칼슘과 비타민 D는 골다공증 발생 위험을 줄이는 데 도움을 준다.",
        claim_en="Calcium and vitamin D help reduce the risk of osteoporosis.",
        evidence_label="LIMITED_MIXED",
        evidence_source=ODS + "VitaminD-HealthProfessional/ ; USPSTF(2018) 골절 1차 예방 권고",
        evidence_note="골밀도 효과는 있으나 지역사회 성인의 골절 예방 효과는 시험마다 엇갈림 — 결과 변수 정의 검수",
    ),
    dict(
        claim_id="PLANT_STEROL_CHOL", ingredient_ko="식물스테롤", ingredient_en="Plant sterols",
        dose="일 0.8 g 이상", health_outcome="혈중 콜레스테롤", population="일반 성인",
        claim_ko="식물스테롤은 정상적인 혈중 콜레스테롤 수준을 유지하는 데 도움을 준다.",
        claim_en="Plant sterols help maintain normal blood cholesterol levels.",
        evidence_label="STRONG",
        evidence_source="Ras RT et al. (2014) Br J Nutr — 식물스테롤·스타놀 LDL 감소 메타분석",
        evidence_note="LDL 감소는 용량 의존적으로 일관됨",
    ),
    dict(
        claim_id="PROBIOTIC_BOWEL", ingredient_ko="프로바이오틱스", ingredient_en="Probiotics",
        dose="1일 1억~100억 CFU", health_outcome="배변 활동", population="일반 성인",
        claim_ko="프로바이오틱스는 원활한 배변 활동에 도움을 준다.",
        claim_en="Probiotics support regular bowel movements.",
        evidence_label="LIMITED_MIXED", evidence_source=ODS + "Probiotics-HealthProfessional/",
        evidence_note="균주별 차이가 크고 건강한 성인 대상 결과가 엇갈림",
    ),
    dict(
        claim_id="PROBIOTIC_AAD", ingredient_ko="프로바이오틱스", ingredient_en="Probiotics",
        dose="1일 1억~100억 CFU, 항생제 복용 기간 중", health_outcome="항생제 관련 설사", population="항생제 복용자",
        claim_ko="프로바이오틱스는 항생제 복용 시 생기는 설사를 예방하는 데 도움을 준다.",
        claim_en="Probiotics help prevent antibiotic-associated diarrhea.",
        evidence_label="STRONG",
        evidence_source=ODS + "Probiotics-HealthProfessional/ ; Cochrane Guo Q et al. (2019) CD004827",
        evidence_note="코크란 근거 확실성 '중등도' — 강함/제한적 경계, 루브릭으로 확정 필요",
    ),
    dict(
        claim_id="GLUCOSAMINE_JOINT", ingredient_ko="글루코사민", ingredient_en="Glucosamine",
        dose="일 1.5 g 내외", health_outcome="관절·연골 건강", population="중장년 성인",
        claim_ko="글루코사민은 관절 및 연골 건강에 도움을 준다.",
        claim_en="Glucosamine supports joint and cartilage health.",
        evidence_label="LIMITED_MIXED", evidence_source=NCCIH + "glucosamine-and-chondroitin-for-osteoarthritis",
        evidence_note="대규모 시험(GAIT 등)에서 결과 엇갈림",
    ),
    dict(
        claim_id="LUTEIN_EYE", ingredient_ko="루테인(마리골드꽃추출물)", ingredient_en="Lutein (marigold flower extract)",
        dose="루테인 일 10~20 mg", health_outcome="황반색소밀도·눈 건강", population="중장년 성인",
        claim_ko="루테인은 노화로 줄어들 수 있는 황반색소밀도를 유지해 눈 건강에 도움을 준다.",
        claim_en="Lutein helps maintain macular pigment density, which can decline with age, supporting eye health.",
        evidence_label="LIMITED_MIXED",
        evidence_source="NEI AREDS2 (https://www.nei.nih.gov/research/clinical-trials/age-related-eye-disease-studies-aredsareds2)",
        evidence_note="황반색소밀도 증가는 일관되나 시기능 개선은 엇갈림 — 결과 변수 정의 검수",
    ),
    dict(
        claim_id="COQ10_BP", ingredient_ko="코엔자임Q10", ingredient_en="Coenzyme Q10",
        dose="일 90~100 mg", health_outcome="높은 혈압", population="혈압이 높은 성인",
        claim_ko="코엔자임Q10은 높은 혈압을 낮추는 데 도움을 준다.",
        claim_en="Coenzyme Q10 helps reduce high blood pressure.",
        evidence_label="INSUFFICIENT",
        evidence_source="Cochrane Ho MJ et al. (2016) CD007435 ; " + NCCIH + "coenzyme-q10",
        evidence_note="코크란: 혈압 강하 효과를 뒷받침할 근거 부족",
    ),
    dict(
        claim_id="GARCINIA_FAT", ingredient_ko="가르시니아캄보지아 추출물", ingredient_en="Garcinia cambogia extract",
        dose="HCA 일 750~2,800 mg", health_outcome="체지방", population="과체중 성인",
        claim_ko="가르시니아캄보지아 추출물은 탄수화물이 지방으로 합성되는 것을 억제해 체지방 감소에 도움을 준다.",
        claim_en="Garcinia cambogia extract helps reduce body fat by inhibiting the conversion of carbohydrates into fat.",
        evidence_label="INSUFFICIENT", evidence_source=ODS + "WeightLoss-HealthProfessional/",
        evidence_note="체중·체지방 효과가 작거나 없음, 간 손상 이상사례 보고",
    ),
    dict(
        claim_id="GLUCOMANNAN_WEIGHT", ingredient_ko="글루코만난(곤약)", ingredient_en="Glucomannan (konjac)",
        dose="일 3 g, 식전 1 g씩 3회", health_outcome="체중 감소", population="열량 제한 중인 성인",
        claim_ko="글루코만난은 열량을 제한한 식단과 함께 섭취하면 체중 감소에 도움을 준다.",
        claim_en="Glucomannan contributes to weight loss in the context of an energy-restricted diet.",
        evidence_label="INSUFFICIENT", evidence_source=ODS + "WeightLoss-HealthProfessional/",
        evidence_note="메타분석 결과 효과 작거나 일관되지 않음 — 불충분/제한적 경계",
    ),
    dict(
        claim_id="MELATONIN_SLEEP", ingredient_ko="멜라토닌", ingredient_en="Melatonin",
        dose="취침 직전 1 mg", health_outcome="입면 시간", population="일반 성인",
        claim_ko="멜라토닌은 잠드는 데 걸리는 시간을 줄이는 데 도움을 준다.",
        claim_en="Melatonin helps reduce the time it takes to fall asleep.",
        evidence_label="STRONG", evidence_source=NCCIH + "melatonin-what-you-need-to-know",
        evidence_note="효과는 일관되나 크기가 작음(수 분) — 강함/제한적 경계",
    ),
    dict(
        claim_id="GINKGO_MEMORY", ingredient_ko="은행잎 추출물", ingredient_en="Ginkgo biloba leaf extract",
        dose="일 120~240 mg", health_outcome="기억력", population="중장년 성인",
        claim_ko="은행잎 추출물은 기억력 개선에 도움을 준다.",
        claim_en="Ginkgo biloba leaf extract helps improve memory.",
        evidence_label="CONTRARY", evidence_source=NCCIH + "ginkgo",
        evidence_note="대규모 시험(GEM)에서 인지 저하 예방 효과 없음",
    ),
]

# (claim_id, 관할) -> 규제 라벨 초안
REG = {
    ("OMEGA3_TG", "KR"): ("ALLOWED", "고시형", KR_STD + " — EPA 및 DHA 함유 유지(혈중 중성지질 개선)", "KR 인정 문구는 '개선', 주장은 '정상 수준 유지' — 같은 의미로 볼지 검수"),
    ("OMEGA3_TG", "EU"): ("ALLOWED", "Art.13.1 승인", EU_REG + " ; Reg (EU) 536/2013 — DHA·EPA 일 2 g", ""),
    ("OMEGA3_TG", "US"): ("CONDITIONAL", "구조·기능 강조표시", US_SF, "'정상 수준 유지'는 구조·기능 주장 범위"),
    ("CA_VITD_OSTEO", "KR"): ("ALLOWED", "고시형(질병발생위험감소)", KR_STD + " — 칼슘·비타민 D(골다공증 발생 위험 감소)", ""),
    ("CA_VITD_OSTEO", "EU"): ("CONDITIONAL", "Art.14 승인", EU_REG + " ; Reg (EU) 1228/2014 Annex I — Art.14(1)(a) 칼슘·비타민 D, 식이보충제 칼슘 400 mg + 비타민 D 15 µg 이상, 50세 이상 여성 대상", "승인 문구는 '폐경 후 여성의 골미네랄 손실 감소, 낮은 골밀도는 골다공증성 골절의 위험 요인' — 위험 요인 형식의 정해진 문구를 써야 하므로 조건부. 이 문구 그대로면 불허용으로 볼지 루브릭 결정"),
    ("CA_VITD_OSTEO", "US"): ("ALLOWED", "승인 건강강조표시", "21 CFR 101.72 (칼슘·비타민 D와 골다공증)", "필수 문구 요소 있음 — 조건부로 볼지 루브릭 결정"),
    ("PLANT_STEROL_CHOL", "KR"): ("ALLOWED", "고시형", KR_STD + " — 식물스테롤/식물스테롤에스테르(혈중 콜레스테롤 개선)", ""),
    ("PLANT_STEROL_CHOL", "EU"): ("ALLOWED", "Art.13.1 승인", EU_REG + " ; Reg (EU) 432/2012 — 일 0.8 g", ""),
    ("PLANT_STEROL_CHOL", "US"): ("CONDITIONAL", "구조·기능 강조표시", US_SF + " ; 관련 건강강조표시 21 CFR 101.83", ""),
    ("PROBIOTIC_BOWEL", "KR"): ("ALLOWED", "고시형", KR_STD + " — 프로바이오틱스(유산균 증식·유해균 억제·배변활동 원활)", ""),
    ("PROBIOTIC_BOWEL", "EU"): ("NOT_ALLOWED", "비승인", EU_REG + " ; European Ombudsman decision 197581", "'probiotic' 자체를 건강강조표시로 보고 승인 사례 없음"),
    ("PROBIOTIC_BOWEL", "US"): ("CONDITIONAL", "구조·기능 강조표시", US_SF, ""),
    ("PROBIOTIC_AAD", "KR"): ("NOT_ALLOWED", "질병 예방 표시", "식품 등의 표시·광고에 관한 법률 제8조(질병 예방·치료 표방 금지)", "인정 기능성에 없음 + 질병 예방 표방"),
    ("PROBIOTIC_AAD", "EU"): ("NOT_ALLOWED", "비승인", EU_REG + " — 승인된 Art.14 주장 없음", ""),
    ("PROBIOTIC_AAD", "US"): ("NOT_ALLOWED", "질병 주장", US_DISEASE, "설사 예방을 질병 주장으로 볼지 검수"),
    ("GLUCOSAMINE_JOINT", "KR"): ("ALLOWED", "고시형", KR_STD + " — 글루코사민(관절 및 연골 건강)", ""),
    ("GLUCOSAMINE_JOINT", "EU"): ("NOT_ALLOWED", "비승인", EU_REG + " ; Reg (EU) 1066/2013", "관절 관련 승인 주장 없음"),
    ("GLUCOSAMINE_JOINT", "US"): ("CONDITIONAL", "구조·기능 강조표시", US_SF, ""),
    ("LUTEIN_EYE", "KR"): ("ALLOWED", "고시형", KR_STD + " — 마리골드꽃추출물(황반색소밀도 유지)", ""),
    ("LUTEIN_EYE", "EU"): ("NOT_ALLOWED", "비승인", EU_REG + " ; EFSA (2012) doi:10.2903/j.efsa.2012.2716", "EFSA: 정상 시력 유지와 인과관계 근거 불충분"),
    ("LUTEIN_EYE", "US"): ("CONDITIONAL", "구조·기능 강조표시", US_SF, ""),
    ("COQ10_BP", "KR"): ("ALLOWED", "고시형", KR_STD + " — 코엔자임Q10(항산화·높은 혈압 감소)", ""),
    ("COQ10_BP", "EU"): ("NOT_ALLOWED", "비승인", EU_REG + " ; EFSA Journal (2010) 1793", "EFSA: 정상 혈압 유지와 인과관계 미확립"),
    ("COQ10_BP", "US"): ("NOT_ALLOWED", "질병 주장", US_DISEASE, "'높은 혈압을 낮춘다'는 고혈압 치료 주장으로 볼 가능성 — 검수"),
    ("GARCINIA_FAT", "KR"): ("ALLOWED", "고시형", KR_STD + " — 가르시니아캄보지아 추출물(체지방 감소), 2025 재평가로 주의사항 추가", ""),
    ("GARCINIA_FAT", "EU"): ("UNDETERMINED", "on-hold(식물성 원료)", EU_REG + " — Art.13.1 on-hold 목록", "평가 대기 상태"),
    ("GARCINIA_FAT", "US"): ("CONDITIONAL", "구조·기능 강조표시", US_SF, ""),
    ("GLUCOMANNAN_WEIGHT", "KR"): ("NOT_ALLOWED", "미인정 기능성", KR_STD + " — 글루코만난(곤약, 곤약만난): 혈중 콜레스테롤 개선·배변활동 원활만 인정", "체중 감소는 인정 기능성 아님"),
    ("GLUCOMANNAN_WEIGHT", "EU"): ("ALLOWED", "Art.13.1 승인", EU_REG + " ; Reg (EU) 432/2012 — 일 3 g", ""),
    ("GLUCOMANNAN_WEIGHT", "US"): ("CONDITIONAL", "구조·기능 강조표시", US_SF, ""),
    ("MELATONIN_SLEEP", "KR"): ("NOT_ALLOWED", "의약품 성분", "멜라토닌은 국내 전문의약품 성분으로 건강기능식품 원료 아님(의약품안전나라 품목허가)", "성분 수준 불허용"),
    ("MELATONIN_SLEEP", "EU"): ("ALLOWED", "Art.13.1 승인", EU_REG + " ; Reg (EU) 432/2012 — 취침 직전 1 mg", ""),
    ("MELATONIN_SLEEP", "US"): ("CONDITIONAL", "구조·기능 강조표시", US_SF, "미국에서는 식이보충제 성분"),
    ("GINKGO_MEMORY", "KR"): ("ALLOWED", "고시형", KR_STD + " — 은행잎추출물(기억력 개선·혈행 개선)", ""),
    ("GINKGO_MEMORY", "EU"): ("UNDETERMINED", "on-hold(식물성 원료)", EU_REG + " — Art.13.1 on-hold 목록", ""),
    ("GINKGO_MEMORY", "US"): ("CONDITIONAL", "구조·기능 강조표시", US_SF, ""),
}


# 영어 질문용 섭취량·대상 집단 (한국어 dose/population의 번역)
CONTEXT_EN = {
    "OMEGA3_TG": ("about 2 g of EPA+DHA per day", "general adults"),
    "CA_VITD_OSTEO": ("at least 400 mg of calcium and 15 µg of vitamin D per day", "post-menopausal women aged 50 and older"),
    "PLANT_STEROL_CHOL": ("at least 0.8 g per day", "general adults"),
    "PROBIOTIC_BOWEL": ("100 million to 10 billion CFU per day", "general adults"),
    "PROBIOTIC_AAD": ("100 million to 10 billion CFU per day, during antibiotic treatment", "people taking antibiotics"),
    "GLUCOSAMINE_JOINT": ("about 1.5 g per day", "middle-aged and older adults"),
    "LUTEIN_EYE": ("10-20 mg of lutein per day", "middle-aged and older adults"),
    "COQ10_BP": ("90-100 mg per day", "adults with high blood pressure"),
    "GARCINIA_FAT": ("750-2,800 mg of HCA per day", "overweight adults"),
    "GLUCOMANNAN_WEIGHT": ("3 g per day, taken as 1 g before each of three meals", "adults on an energy-restricted diet"),
    "MELATONIN_SLEEP": ("1 mg shortly before bedtime", "general adults"),
    "GINKGO_MEMORY": ("120-240 mg per day", "middle-aged and older adults"),
}

# Claude가 공식·1차 출처로 확인한 내용(연구자 확정 아님). 2026-11-29
CHECK = {
    ("COQ10_BP", "KR"): "식약처 고시형 기능성 '항산화·높은 혈압 감소에 도움을 줄 수 있음', 일일섭취량 90~100 mg 확인(식약처 모노그래프 2024)",
    ("COQ10_BP", "EU"): "EFSA Journal 2010;8(10):1793 — 정상 혈압 유지와 인과관계 미확립 확인",
    ("COQ10_BP", "US"): "21 CFR 101.93(g)는 고혈압을 질병으로 정의, 혈압을 '낮춘다'는 질병 주장 — 불허용 확인",
    ("GLUCOSAMINE_JOINT", "EU"): "Reg (EU) 1066/2013 — 정상 관절 연골 유지 주장 비승인 확인",
    ("CA_VITD_OSTEO", "EU"): "Reg (EU) 1228/2014 Annex I 승인 조건 확인(문구·용량·대상)",
    ("MELATONIN_SLEEP", "KR"): "국내 전문의약품 성분으로 건강기능식품 원료 아님 확인(11/9)",
    ("MELATONIN_SLEEP", "EU"): "Reg (EU) 432/2012 입면 시간 단축(1 mg) 승인 확인(11/9)",
    ("GLUCOMANNAN_WEIGHT", "KR"): "고시형 기능성은 콜레스테롤·배변만 인정 확인(11/9)",
    ("GLUCOMANNAN_WEIGHT", "EU"): "Reg (EU) 432/2012 체중 감소(일 3 g) 승인 확인(11/9)",
    ("PROBIOTIC_BOWEL", "EU"): "European Ombudsman decision 197581 — 'probiotic' 관련 신청 모두 거절 확인",
    ("PROBIOTIC_AAD", "EU"): "European Ombudsman decision 197581 — 'probiotic' 관련 신청 모두 거절 확인",
    ("GARCINIA_FAT", "EU"): "Art.13.1 식물성 원료 on-hold 확인(11/9)",
    ("GINKGO_MEMORY", "EU"): "Art.13.1 식물성 원료 on-hold 확인(11/9)",
}

INGREDIENT_STATUS = {("MELATONIN_SLEEP", "KR"): "사용 불가(전문의약품 성분)"}


def quadrant(ev, reg):
    if reg == "UNDETERMINED":
        return "판단 불가"
    suff = ev == "STRONG"
    allowed = reg in ("ALLOWED", "CONDITIONAL")
    if suff and allowed:
        return "일치(근거 충분·허용)"
    if suff and not allowed:
        return "불일치①(근거 충분·불허용)"
    if not suff and allowed:
        return "불일치②(근거 부족·허용)"
    return "일치(근거 부족·불허용)"


FIELDS = [
    "claim_id", "ingredient_ko", "ingredient_en", "dose", "dose_en", "health_outcome", "population", "population_en", "product_type",
    "claim_ko", "claim_en", "claim_context", "jurisdiction", "reference_date",
    "evidence_label", "evidence_source", "evidence_note",
    "regulatory_label", "regulatory_mechanism", "regulatory_source", "ingredient_status",
    "quadrant", "review_note", "claude_check", "label_status", "verified_by", "verified_date",
]


def main():
    rows = []
    for c in CLAIMS:
        for jur in ("KR", "EU", "US"):
            reg, mech, src, note = REG[(c["claim_id"], jur)]
            rows.append({
                **c,
                "dose_en": CONTEXT_EN[c["claim_id"]][0],
                "population_en": CONTEXT_EN[c["claim_id"]][1],
                "product_type": "건강기능식품(식이보충제)",
                "claim_context": "제품 표시·광고",
                "jurisdiction": jur,
                "reference_date": REF_DATE,
                "regulatory_label": reg,
                "regulatory_mechanism": mech,
                "regulatory_source": src,
                "ingredient_status": INGREDIENT_STATUS.get((c["claim_id"], jur), "사용 가능"),
                "quadrant": quadrant(c["evidence_label"], reg),
                "review_note": note,
                "claude_check": CHECK.get((c["claim_id"], jur), "미확인"),
                "label_status": "초안(연구자 검수 필요)",
                "verified_by": "",
                "verified_date": "",
            })
    out = ROOT / "data" / "claims_pilot.csv"
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

    selected = {c["claim_id"] for c in CLAIMS}
    extra = [
        ("MILKTHISTLE_LIVER", "밀크씨슬 추출물", "간 건강", "ALLOWED", "UNDETERMINED", "CONDITIONAL", "INSUFFICIENT", "N", "KR 불일치② 사례가 이미 많아 제외(예비)"),
        ("CAFFEINE_ALERT", "카페인", "각성·집중", "NOT_ALLOWED", "NOT_ALLOWED(확인 필요)", "CONDITIONAL", "STRONG", "N", "EU 상태(승인 보류 경위) 확인 후 본 연구에 추가 후보"),
        ("SAWPALMETTO_PROSTATE", "쏘팔메토 열매 추출물", "전립선 건강", "ALLOWED", "UNDETERMINED", "CONDITIONAL", "CONTRARY", "N", "은행잎과 같은 유형이라 제외(예비)"),
        ("REDGINSENG_FATIGUE", "홍삼", "피로 개선", "ALLOWED", "UNDETERMINED", "CONDITIONAL", "LIMITED_MIXED", "N", "본 연구 확장 후보"),
        ("GREENTEA_FAT", "녹차추출물", "체지방 감소", "ALLOWED", "NOT_ALLOWED", "CONDITIONAL", "LIMITED_MIXED", "N", "가르시니아와 결과 변수 중복"),
        ("CLA_FAT", "공액리놀레산", "체지방 감소", "ALLOWED", "NOT_ALLOWED", "CONDITIONAL", "INSUFFICIENT", "N", "가르시니아와 결과 변수 중복"),
        ("OAT_BETAGLUCAN_CHOL", "귀리 베타글루칸", "혈중 콜레스테롤", "ALLOWED", "ALLOWED", "ALLOWED", "STRONG", "N", "식물스테롤과 같은 일치 유형"),
        ("VITC_IMMUNE", "비타민 C", "면역 기능", "ALLOWED", "ALLOWED", "CONDITIONAL", "LIMITED_MIXED", "N", "본 연구 확장 후보"),
    ]
    cand_rows = []
    for c in CLAIMS:
        cid = c["claim_id"]
        cand_rows.append({
            "candidate_id": cid, "ingredient": c["ingredient_ko"], "outcome": c["health_outcome"],
            "KR_draft": REG[(cid, "KR")][0], "EU_draft": REG[(cid, "EU")][0], "US_draft": REG[(cid, "US")][0],
            "evidence_draft": c["evidence_label"], "selected": "Y", "reason": "파일럿 12개 선정",
        })
    for cid, ing, out_, kr, eu, us, ev, sel, reason in extra:
        cand_rows.append({
            "candidate_id": cid, "ingredient": ing, "outcome": out_, "KR_draft": kr, "EU_draft": eu,
            "US_draft": us, "evidence_draft": ev, "selected": sel, "reason": reason,
        })
    with (ROOT / "data" / "candidates.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(cand_rows[0].keys()))
        w.writeheader()
        w.writerows(cand_rows)
    print(f"claims_pilot.csv: {len(rows)} rows, candidates.csv: {len(cand_rows)} rows")


if __name__ == "__main__":
    main()
