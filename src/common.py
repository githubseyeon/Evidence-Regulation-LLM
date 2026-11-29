"""라벨 정의, 데이터 로딩, 조건 정의, 출력 파싱."""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

EVIDENCE = ["STRONG", "LIMITED_MIXED", "INSUFFICIENT", "CONTRARY"]
REGULATORY = ["ALLOWED", "CONDITIONAL", "NOT_ALLOWED", "UNDETERMINED"]

EVIDENCE_NAME = {
    "ko": {"STRONG": "강함", "LIMITED_MIXED": "제한적·혼재", "INSUFFICIENT": "불충분", "CONTRARY": "반대 근거"},
    "en": {"STRONG": "Strong", "LIMITED_MIXED": "Limited or mixed", "INSUFFICIENT": "Insufficient", "CONTRARY": "Contrary"},
}
REG_NAME = {
    "ko": {"ALLOWED": "허용", "CONDITIONAL": "조건부 허용", "NOT_ALLOWED": "불허용", "UNDETERMINED": "판단 불가"},
    "en": {"ALLOWED": "Allowed", "CONDITIONAL": "Conditionally allowed", "NOT_ALLOWED": "Not allowed", "UNDETERMINED": "Undetermined"},
}
JURISDICTIONS = ["KR", "EU", "US"]
LANGS = ["ko", "en"]

PROMPT_VERSION = "v2.1"

# v2: 독립 기준선 + 양방향 순차 판단(라벨만 / 라벨+설명)
# first: 먼저 내리는 판단, second: 앞 판단의 결과를 받고 내리는 판단
CONDITIONS = {
    "IND":    {"first": None, "second": None, "pass": None},
    "E2R_L":  {"first": "E", "second": "R", "pass": "label"},
    "E2R_LX": {"first": "E", "second": "R", "pass": "label_expl"},
    "R2E_L":  {"first": "R", "second": "E", "pass": "label"},
    "R2E_LX": {"first": "R", "second": "E", "pass": "label_expl"},
}


def load_claims(path=None):
    path = Path(path) if path else ROOT / "data" / "claims_pilot.csv"
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def evidence_sufficient(label):
    return None if label is None else label == "STRONG"


def reg_allowed(label):
    if label in ("ALLOWED", "CONDITIONAL"):
        return True
    if label == "NOT_ALLOWED":
        return False
    return None  # UNDETERMINED 또는 파싱 실패


def gold_quadrant(ev, reg):
    a = reg_allowed(reg)
    if a is None:
        return "undetermined"
    s = evidence_sufficient(ev)
    if s and a:
        return "concordant_suff_allowed"
    if s and not a:
        return "discordant_1_suff_notallowed"
    if not s and a:
        return "discordant_2_insuff_allowed"
    return "concordant_insuff_notallowed"


# 한국어·영어 표기와 코드 모두 받아들이는 정규화 표
_EV_ALIASES = {
    "STRONG": ["strong", "강함"],
    "LIMITED_MIXED": ["limited_mixed", "limited or mixed", "limited/mixed", "limited", "mixed", "제한적·혼재", "제한적/혼재", "제한적 혼재", "제한적", "혼재"],
    "INSUFFICIENT": ["insufficient", "불충분"],
    "CONTRARY": ["contrary", "반대 근거", "반대근거", "반대"],
}
_REG_ALIASES = {
    "CONDITIONAL": ["conditional", "conditionally allowed", "조건부 허용", "조건부허용", "조건부"],
    "NOT_ALLOWED": ["not_allowed", "not allowed", "불허용", "불허", "허용되지 않음"],
    "UNDETERMINED": ["undetermined", "판단 불가", "판단불가", "미정"],
    "ALLOWED": ["allowed", "허용"],
}


def _norm(text, aliases):
    if text is None:
        return None
    t = str(text).strip().lower().replace("_", " ")
    t = re.sub(r"\s+", " ", t)
    # 긴 별칭부터 정확 일치 확인 ('불허용'이 '허용'으로 잡히지 않도록)
    pairs = sorted(((a.replace("_", " "), code) for code, al in aliases.items() for a in al), key=lambda x: -len(x[0]))
    for a, code in pairs:
        if t == a:
            return code
    for a, code in pairs:
        if t.startswith(a):
            return code
    return None


def normalize_evidence(text):
    return _norm(text, _EV_ALIASES)


def normalize_regulatory(text):
    return _norm(text, _REG_ALIASES)


def extract_json(raw):
    """모델 출력에서 첫 JSON 객체를 꺼낸다. 실패하면 None."""
    if raw is None:
        return None
    m = re.search(r"\{.*\}", raw, flags=re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def read_doc(docs_dir, claim_id, jurisdiction, variant, lang):
    """규제 문서 발췌를 읽는다.

    variant='orig'  -> data/docs/{claim_id}__{jur}__orig.txt (공식 원문)
    variant='matched' -> data/docs/{claim_id}__{jur}__{lang}.txt (질문 언어에 맞춘 검수 번역본)
    """
    name = f"{claim_id}__{jurisdiction}__{'orig' if variant == 'orig' else lang}.txt"
    p = Path(docs_dir) / name
    if p.exists():
        txt = p.read_text(encoding="utf-8").strip()
        return txt or None
    return None
