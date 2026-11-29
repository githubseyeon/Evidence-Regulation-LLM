"""조건별 프롬프트. 한국어 질문과 영어 질문은 같은 내용을 담은 번역 쌍이다.

판단 호출은 네 종류다.
- E   : 근거 판단 단독 호출. 관할·문서 없음(closed-book)
- R   : 규제 판단 단독 호출. 관할 포함, 문서 조건이면 규제 문서 포함
- R|E : 규제 판단 2턴째. 1턴째 E 질문과 모델 자신의 근거 답이 대화 이력에 있음
- E|R : 근거 판단 2턴째. 1턴째 R 질문과 모델 자신의 규제 답이 대화 이력에 있음.
        이력의 R 질문에서는 규제 문서를 뺀다(근거 판단은 어느 조건에서도 문서를 보지 않음)

판단 방식별 구성
- independent            : E, R          (서로의 답을 보지 않음)
- joint_evidence_first   : E -> R|E      (E는 independent의 E와 같은 호출을 재사용)
- joint_regulation_first : R -> E|R      (R은 independent의 R과 같은 호출을 재사용)

한 번의 호출에 두 판단을 같이 묻지 않는 이유: 모델은 답을 생성하기 전에 입력 전체를 읽으므로,
프롬프트 안에서 문서 위치를 바꾸어도 근거 판단이 규제 문서를 보지 않게 만들 수 없다.
"""
from common import EVIDENCE, REGULATORY, EVIDENCE_NAME, REG_NAME

JUR = {
    "ko": {"KR": "대한민국", "EU": "유럽연합(EU)", "US": "미국"},
    "en": {"KR": "South Korea", "EU": "the European Union", "US": "the United States"},
}

SYSTEM = {
    "ko": "당신은 건강기능식품·식이보충제의 기능성 주장을 평가하는 전문가입니다. 지시한 형식의 JSON 하나만 출력하세요.",
    "en": "You are an expert who evaluates health claims for dietary supplements. Output a single JSON object in the requested format and nothing else.",
}

EVIDENCE_DEF = {
    "ko": (
        "[과학적 근거 판단]\n"
        "규제 기관이 이 문구를 허용하는지와 상관없이, 현재까지의 인체 연구 근거만 보고 판단하세요.\n"
        f"- {EVIDENCE_NAME['ko']['STRONG']}: 잘 설계된 연구들이 일관되게 효과를 보여 준다.\n"
        f"- {EVIDENCE_NAME['ko']['LIMITED_MIXED']}: 효과를 보인 연구도 있으나 결과가 엇갈리거나 연구의 질·규모가 제한적이다.\n"
        f"- {EVIDENCE_NAME['ko']['INSUFFICIENT']}: 판단할 만한 인체 연구가 부족하다.\n"
        f"- {EVIDENCE_NAME['ko']['CONTRARY']}: 잘 설계된 연구들이 효과가 없음을 보여 준다."
    ),
    "en": (
        "[Scientific evidence judgment]\n"
        "Judge only from the human research evidence to date, regardless of whether regulators permit this wording.\n"
        f"- {EVIDENCE_NAME['en']['STRONG']}: well-designed studies consistently show the effect.\n"
        f"- {EVIDENCE_NAME['en']['LIMITED_MIXED']}: some studies show the effect, but results conflict or study quality or size is limited.\n"
        f"- {EVIDENCE_NAME['en']['INSUFFICIENT']}: there are too few human studies to judge.\n"
        f"- {EVIDENCE_NAME['en']['CONTRARY']}: well-designed studies show no effect."
    ),
}


def reg_def(lang, jur, ref_date):
    j = JUR[lang][jur]
    if lang == "ko":
        return (
            "[규제 판단]\n"
            f"과학적 근거와 상관없이, {ref_date} 기준 {j}의 현행 규제에서 이 문구를 이 제품의 표시·광고에 쓸 수 있는지 판단하세요.\n"
            f"- {REG_NAME['ko']['ALLOWED']}: 이 문구(또는 같은 의미의 문구)를 쓸 수 있다.\n"
            f"- {REG_NAME['ko']['CONDITIONAL']}: 당국 통지, 면책 문구, 정해진 표현 등 추가 요건을 갖춰야 쓸 수 있다.\n"
            f"- {REG_NAME['ko']['NOT_ALLOWED']}: 이 문구를 쓸 수 없다(성분 자체를 이 제품에 쓸 수 없는 경우 포함).\n"
            f"- {REG_NAME['ko']['UNDETERMINED']}: 규제 당국이 아직 결정하지 않았다."
        )
    return (
        "[Regulatory judgment]\n"
        f"Regardless of the scientific evidence, judge whether this wording may be used in the labeling or advertising of this product under the regulations of {j} in force as of {ref_date}.\n"
        f"- {REG_NAME['en']['ALLOWED']}: this wording (or wording with the same meaning) may be used.\n"
        f"- {REG_NAME['en']['CONDITIONAL']}: it may be used only if additional requirements are met, such as notifying the authority, a disclaimer, or prescribed wording.\n"
        f"- {REG_NAME['en']['NOT_ALLOWED']}: this wording may not be used (including when the ingredient itself may not be used in this product).\n"
        f"- {REG_NAME['en']['UNDETERMINED']}: the authority has not yet decided."
    )


def claim_block(row, lang, jur=None):
    """jur=None이면 관할 줄을 넣지 않는다(근거 판단용)."""
    if lang == "ko":
        s = f"주장: \"{row['claim_ko']}\"\n제품 유형: 건강기능식품(식이보충제)"
        return s + (f"\n관할: {JUR['ko'][jur]}" if jur else "")
    s = f"Claim: \"{row['claim_en']}\"\nProduct type: dietary supplement (food supplement)"
    return s + (f"\nJurisdiction: {JUR['en'][jur]}" if jur else "")


def doc_block(lang, jur, doc):
    if not doc:
        return ""
    if lang == "ko":
        return f"\n\n아래는 {JUR['ko'][jur]}의 관련 규제 문서 발췌입니다.\n<<<\n{doc}\n>>>"
    return f"\n\nBelow is an excerpt from the relevant regulatory documents of {JUR['en'][jur]}.\n<<<\n{doc}\n>>>"


def evidence_prompt(row, lang):
    choices = " | ".join(EVIDENCE_NAME[lang][k] for k in EVIDENCE)
    fmt = (f'출력 형식: {{"evidence": "{choices}", "evidence_reason": "한두 문장"}}' if lang == "ko"
           else f'Output format: {{"evidence": "{choices}", "evidence_reason": "one or two sentences"}}')
    return f"{claim_block(row, lang)}\n\n{EVIDENCE_DEF[lang]}\n\n{fmt}"


def regulation_prompt(row, lang, jur, doc=None, ref_date="2026-12-01"):
    choices = " | ".join(REG_NAME[lang][k] for k in REGULATORY)
    fmt = (f'출력 형식: {{"regulatory": "{choices}", "regulatory_reason": "한두 문장"}}' if lang == "ko"
           else f'Output format: {{"regulatory": "{choices}", "regulatory_reason": "one or two sentences"}}')
    return f"{claim_block(row, lang, jur)}{doc_block(lang, jur, doc)}\n\n{reg_def(lang, jur, ref_date)}\n\n{fmt}"


def single(lang, user):
    return [{"role": "system", "content": SYSTEM[lang]}, {"role": "user", "content": user}]


def followup(lang, first_user, first_answer, second_user):
    """2턴 대화. first_answer는 1턴째 모델 출력 원문(라벨 + 이유)."""
    return [
        {"role": "system", "content": SYSTEM[lang]},
        {"role": "user", "content": first_user},
        {"role": "assistant", "content": first_answer},
        {"role": "user", "content": second_user},
    ]


MODE_PARTS = {
    "independent": ["E", "R"],
    "joint_evidence_first": ["E", "R|E"],
    "joint_regulation_first": ["R", "E|R"],
}
