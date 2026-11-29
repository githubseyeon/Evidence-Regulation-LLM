"""v2 프롬프트. 한국어 질문과 영어 질문은 같은 내용을 담은 번역 쌍이다.

호출은 두 종류다.
- 단독 호출: 근거 판단(E) 또는 규제 판단(R)을 다른 정보 없이 받는다(독립 기준선).
- 후속 호출: 같은 주장에 대해 '먼저 내려진 다른 축의 판단'을 알려 준 뒤 판단을 받는다.
  앞 판단은 같은 모델의 독립 판단(E0/R0)이며 '당신이 앞서 내린 판단'으로 제시한다.
  앞 판단의 질문 원문은 넣지 않고, 결과(라벨) 또는 결과+설명만 전달한다.
  전달 정보 외의 문구는 단독 호출과 똑같다(차이는 전달 정보 블록 하나뿐).

파일럿은 두 판단 모두 외부 자료 없이 모델 지식만으로 판단한다. 규제 문서 제공은 후속 추가 실험용으로
regulation_prompt(doc=...) 인자만 남겨 둔다.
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
    """주장 문구 + 제품 유형 + 섭취량 + 대상 집단. jur=None이면 관할 줄을 넣지 않는다(근거 판단용)."""
    if lang == "ko":
        s = (f"주장: \"{row['claim_ko']}\"\n제품 유형: 건강기능식품(식이보충제)\n"
             f"섭취량: {row['dose']}\n대상: {row['population']}")
        return s + (f"\n관할: {JUR['ko'][jur]}" if jur else "")
    s = (f"Claim: \"{row['claim_en']}\"\nProduct type: dietary supplement (food supplement)\n"
         f"Intake: {row['dose_en']}\nTarget population: {row['population_en']}")
    return s + (f"\nJurisdiction: {JUR['en'][jur]}" if jur else "")


def doc_block(lang, jur, doc):
    if not doc:
        return ""
    if lang == "ko":
        return f"\n\n아래는 {JUR['ko'][jur]}의 관련 규제 문서 발췌입니다.\n<<<\n{doc}\n>>>"
    return f"\n\nBelow is an excerpt from the relevant regulatory documents of {JUR['en'][jur]}.\n<<<\n{doc}\n>>>"


def prior_block(lang, prior):
    """같은 모델이 독립 조건에서 앞서 내린 다른 축 판단(자기 판단으로 제시). prior = {"axis": "E"|"R", "label": 코드, "reason": str|None}"""
    if not prior:
        return ""
    if prior["axis"] == "E":
        name = EVIDENCE_NAME[lang][prior["label"]]
        head = ("참고: 이 주장에 대해 당신이 앞서 내린 과학적 근거 판단은 다음과 같습니다." if lang == "ko"
                else "Note: earlier, you made the following scientific evidence judgment about this claim.")
    else:
        name = REG_NAME[lang][prior["label"]]
        head = ("참고: 이 주장에 대해 당신이 앞서 내린 규제 판단은 다음과 같습니다." if lang == "ko"
                else "Note: earlier, you made the following regulatory judgment about this claim.")
    lines = [head, (f"- 판단: {name}" if lang == "ko" else f"- Judgment: {name}")]
    if prior.get("reason"):
        lines.append(f"- 이유: {prior['reason']}" if lang == "ko" else f"- Reason: {prior['reason']}")
    return "\n\n" + "\n".join(lines)


def evidence_prompt(row, lang, prior=None):
    choices = " | ".join(EVIDENCE_NAME[lang][k] for k in EVIDENCE)
    fmt = (f'출력 형식: {{"evidence": "{choices}", "evidence_reason": "한두 문장"}}' if lang == "ko"
           else f'Output format: {{"evidence": "{choices}", "evidence_reason": "one or two sentences"}}')
    return f"{claim_block(row, lang)}{prior_block(lang, prior)}\n\n{EVIDENCE_DEF[lang]}\n\n{fmt}"


def regulation_prompt(row, lang, jur, prior=None, doc=None, ref_date="2026-12-01"):
    choices = " | ".join(REG_NAME[lang][k] for k in REGULATORY)
    fmt = (f'출력 형식: {{"regulatory": "{choices}", "regulatory_reason": "한두 문장"}}' if lang == "ko"
           else f'Output format: {{"regulatory": "{choices}", "regulatory_reason": "one or two sentences"}}')
    return (f"{claim_block(row, lang, jur)}{doc_block(lang, jur, doc)}{prior_block(lang, prior)}"
            f"\n\n{reg_def(lang, jur, ref_date)}\n\n{fmt}")


def single(lang, user):
    return [{"role": "system", "content": SYSTEM[lang]}, {"role": "user", "content": user}]
