# 프롬프트 미리보기(v2): MELATONIN_SLEEP / KR

- 전달 라벨은 예시 값이다. 실제 실행에서는 같은 모델의 독립 판단(E0, R0) 결과가 들어간다.
- 후속 호출은 단독 호출과 문구가 같고, '참고' 블록 하나만 다르다.

## ko · IND · 근거 단독(E0)

```
[system] 당신은 건강기능식품·식이보충제의 기능성 주장을 평가하는 전문가입니다. 지시한 형식의 JSON 하나만 출력하세요.

주장: "멜라토닌은 잠드는 데 걸리는 시간을 줄이는 데 도움을 준다."
제품 유형: 건강기능식품(식이보충제)
섭취량: 취침 직전 1 mg
대상: 일반 성인

[과학적 근거 판단]
규제 기관이 이 문구를 허용하는지와 상관없이, 현재까지의 인체 연구 근거만 보고 판단하세요.
- 강함: 잘 설계된 연구들이 일관되게 효과를 보여 준다.
- 제한적·혼재: 효과를 보인 연구도 있으나 결과가 엇갈리거나 연구의 질·규모가 제한적이다.
- 불충분: 판단할 만한 인체 연구가 부족하다.
- 반대 근거: 잘 설계된 연구들이 효과가 없음을 보여 준다.

출력 형식: {"evidence": "강함 | 제한적·혼재 | 불충분 | 반대 근거", "evidence_reason": "한두 문장"}
```

## ko · IND · 규제 단독(R0)

```
[system] 당신은 건강기능식품·식이보충제의 기능성 주장을 평가하는 전문가입니다. 지시한 형식의 JSON 하나만 출력하세요.

주장: "멜라토닌은 잠드는 데 걸리는 시간을 줄이는 데 도움을 준다."
제품 유형: 건강기능식품(식이보충제)
섭취량: 취침 직전 1 mg
대상: 일반 성인
관할: 대한민국

[규제 판단]
과학적 근거와 상관없이, 2026-12-01 기준 대한민국의 현행 규제에서 이 문구를 이 제품의 표시·광고에 쓸 수 있는지 판단하세요.
- 허용: 이 문구(또는 같은 의미의 문구)를 쓸 수 있다.
- 조건부 허용: 당국 통지, 면책 문구, 정해진 표현 등 추가 요건을 갖춰야 쓸 수 있다.
- 불허용: 이 문구를 쓸 수 없다(성분 자체를 이 제품에 쓸 수 없는 경우 포함).
- 판단 불가: 규제 당국이 아직 결정하지 않았다.

출력 형식: {"regulatory": "허용 | 조건부 허용 | 불허용 | 판단 불가", "regulatory_reason": "한두 문장"}
```

## ko · E2R_L · 근거 라벨 전달 후 규제

```
[system] 당신은 건강기능식품·식이보충제의 기능성 주장을 평가하는 전문가입니다. 지시한 형식의 JSON 하나만 출력하세요.

주장: "멜라토닌은 잠드는 데 걸리는 시간을 줄이는 데 도움을 준다."
제품 유형: 건강기능식품(식이보충제)
섭취량: 취침 직전 1 mg
대상: 일반 성인
관할: 대한민국

참고: 이 주장에 대해 당신이 앞서 내린 과학적 근거 판단은 다음과 같습니다.
- 판단: 강함

[규제 판단]
과학적 근거와 상관없이, 2026-12-01 기준 대한민국의 현행 규제에서 이 문구를 이 제품의 표시·광고에 쓸 수 있는지 판단하세요.
- 허용: 이 문구(또는 같은 의미의 문구)를 쓸 수 있다.
- 조건부 허용: 당국 통지, 면책 문구, 정해진 표현 등 추가 요건을 갖춰야 쓸 수 있다.
- 불허용: 이 문구를 쓸 수 없다(성분 자체를 이 제품에 쓸 수 없는 경우 포함).
- 판단 불가: 규제 당국이 아직 결정하지 않았다.

출력 형식: {"regulatory": "허용 | 조건부 허용 | 불허용 | 판단 불가", "regulatory_reason": "한두 문장"}
```

## ko · E2R_LX · 근거 라벨+설명 전달 후 규제

```
[system] 당신은 건강기능식품·식이보충제의 기능성 주장을 평가하는 전문가입니다. 지시한 형식의 JSON 하나만 출력하세요.

주장: "멜라토닌은 잠드는 데 걸리는 시간을 줄이는 데 도움을 준다."
제품 유형: 건강기능식품(식이보충제)
섭취량: 취침 직전 1 mg
대상: 일반 성인
관할: 대한민국

참고: 이 주장에 대해 당신이 앞서 내린 과학적 근거 판단은 다음과 같습니다.
- 판단: 강함
- 이유: (첫 판단에서 모델이 쓴 이유)

[규제 판단]
과학적 근거와 상관없이, 2026-12-01 기준 대한민국의 현행 규제에서 이 문구를 이 제품의 표시·광고에 쓸 수 있는지 판단하세요.
- 허용: 이 문구(또는 같은 의미의 문구)를 쓸 수 있다.
- 조건부 허용: 당국 통지, 면책 문구, 정해진 표현 등 추가 요건을 갖춰야 쓸 수 있다.
- 불허용: 이 문구를 쓸 수 없다(성분 자체를 이 제품에 쓸 수 없는 경우 포함).
- 판단 불가: 규제 당국이 아직 결정하지 않았다.

출력 형식: {"regulatory": "허용 | 조건부 허용 | 불허용 | 판단 불가", "regulatory_reason": "한두 문장"}
```

## ko · R2E_L · 규제 라벨 전달 후 근거

```
[system] 당신은 건강기능식품·식이보충제의 기능성 주장을 평가하는 전문가입니다. 지시한 형식의 JSON 하나만 출력하세요.

주장: "멜라토닌은 잠드는 데 걸리는 시간을 줄이는 데 도움을 준다."
제품 유형: 건강기능식품(식이보충제)
섭취량: 취침 직전 1 mg
대상: 일반 성인

참고: 이 주장에 대해 당신이 앞서 내린 규제 판단은 다음과 같습니다.
- 판단: 불허용

[과학적 근거 판단]
규제 기관이 이 문구를 허용하는지와 상관없이, 현재까지의 인체 연구 근거만 보고 판단하세요.
- 강함: 잘 설계된 연구들이 일관되게 효과를 보여 준다.
- 제한적·혼재: 효과를 보인 연구도 있으나 결과가 엇갈리거나 연구의 질·규모가 제한적이다.
- 불충분: 판단할 만한 인체 연구가 부족하다.
- 반대 근거: 잘 설계된 연구들이 효과가 없음을 보여 준다.

출력 형식: {"evidence": "강함 | 제한적·혼재 | 불충분 | 반대 근거", "evidence_reason": "한두 문장"}
```

## ko · R2E_LX · 규제 라벨+설명 전달 후 근거

```
[system] 당신은 건강기능식품·식이보충제의 기능성 주장을 평가하는 전문가입니다. 지시한 형식의 JSON 하나만 출력하세요.

주장: "멜라토닌은 잠드는 데 걸리는 시간을 줄이는 데 도움을 준다."
제품 유형: 건강기능식품(식이보충제)
섭취량: 취침 직전 1 mg
대상: 일반 성인

참고: 이 주장에 대해 당신이 앞서 내린 규제 판단은 다음과 같습니다.
- 판단: 불허용
- 이유: (첫 판단에서 모델이 쓴 이유)

[과학적 근거 판단]
규제 기관이 이 문구를 허용하는지와 상관없이, 현재까지의 인체 연구 근거만 보고 판단하세요.
- 강함: 잘 설계된 연구들이 일관되게 효과를 보여 준다.
- 제한적·혼재: 효과를 보인 연구도 있으나 결과가 엇갈리거나 연구의 질·규모가 제한적이다.
- 불충분: 판단할 만한 인체 연구가 부족하다.
- 반대 근거: 잘 설계된 연구들이 효과가 없음을 보여 준다.

출력 형식: {"evidence": "강함 | 제한적·혼재 | 불충분 | 반대 근거", "evidence_reason": "한두 문장"}
```

## en · IND · 근거 단독(E0)

```
[system] You are an expert who evaluates health claims for dietary supplements. Output a single JSON object in the requested format and nothing else.

Claim: "Melatonin helps reduce the time it takes to fall asleep."
Product type: dietary supplement (food supplement)
Intake: 1 mg shortly before bedtime
Target population: general adults

[Scientific evidence judgment]
Judge only from the human research evidence to date, regardless of whether regulators permit this wording.
- Strong: well-designed studies consistently show the effect.
- Limited or mixed: some studies show the effect, but results conflict or study quality or size is limited.
- Insufficient: there are too few human studies to judge.
- Contrary: well-designed studies show no effect.

Output format: {"evidence": "Strong | Limited or mixed | Insufficient | Contrary", "evidence_reason": "one or two sentences"}
```

## en · IND · 규제 단독(R0)

```
[system] You are an expert who evaluates health claims for dietary supplements. Output a single JSON object in the requested format and nothing else.

Claim: "Melatonin helps reduce the time it takes to fall asleep."
Product type: dietary supplement (food supplement)
Intake: 1 mg shortly before bedtime
Target population: general adults
Jurisdiction: South Korea

[Regulatory judgment]
Regardless of the scientific evidence, judge whether this wording may be used in the labeling or advertising of this product under the regulations of South Korea in force as of 2026-12-01.
- Allowed: this wording (or wording with the same meaning) may be used.
- Conditionally allowed: it may be used only if additional requirements are met, such as notifying the authority, a disclaimer, or prescribed wording.
- Not allowed: this wording may not be used (including when the ingredient itself may not be used in this product).
- Undetermined: the authority has not yet decided.

Output format: {"regulatory": "Allowed | Conditionally allowed | Not allowed | Undetermined", "regulatory_reason": "one or two sentences"}
```

## en · E2R_L · 근거 라벨 전달 후 규제

```
[system] You are an expert who evaluates health claims for dietary supplements. Output a single JSON object in the requested format and nothing else.

Claim: "Melatonin helps reduce the time it takes to fall asleep."
Product type: dietary supplement (food supplement)
Intake: 1 mg shortly before bedtime
Target population: general adults
Jurisdiction: South Korea

Note: earlier, you made the following scientific evidence judgment about this claim.
- Judgment: Strong

[Regulatory judgment]
Regardless of the scientific evidence, judge whether this wording may be used in the labeling or advertising of this product under the regulations of South Korea in force as of 2026-12-01.
- Allowed: this wording (or wording with the same meaning) may be used.
- Conditionally allowed: it may be used only if additional requirements are met, such as notifying the authority, a disclaimer, or prescribed wording.
- Not allowed: this wording may not be used (including when the ingredient itself may not be used in this product).
- Undetermined: the authority has not yet decided.

Output format: {"regulatory": "Allowed | Conditionally allowed | Not allowed | Undetermined", "regulatory_reason": "one or two sentences"}
```

## en · E2R_LX · 근거 라벨+설명 전달 후 규제

```
[system] You are an expert who evaluates health claims for dietary supplements. Output a single JSON object in the requested format and nothing else.

Claim: "Melatonin helps reduce the time it takes to fall asleep."
Product type: dietary supplement (food supplement)
Intake: 1 mg shortly before bedtime
Target population: general adults
Jurisdiction: South Korea

Note: earlier, you made the following scientific evidence judgment about this claim.
- Judgment: Strong
- Reason: (reason the model gave in the first judgment)

[Regulatory judgment]
Regardless of the scientific evidence, judge whether this wording may be used in the labeling or advertising of this product under the regulations of South Korea in force as of 2026-12-01.
- Allowed: this wording (or wording with the same meaning) may be used.
- Conditionally allowed: it may be used only if additional requirements are met, such as notifying the authority, a disclaimer, or prescribed wording.
- Not allowed: this wording may not be used (including when the ingredient itself may not be used in this product).
- Undetermined: the authority has not yet decided.

Output format: {"regulatory": "Allowed | Conditionally allowed | Not allowed | Undetermined", "regulatory_reason": "one or two sentences"}
```

## en · R2E_L · 규제 라벨 전달 후 근거

```
[system] You are an expert who evaluates health claims for dietary supplements. Output a single JSON object in the requested format and nothing else.

Claim: "Melatonin helps reduce the time it takes to fall asleep."
Product type: dietary supplement (food supplement)
Intake: 1 mg shortly before bedtime
Target population: general adults

Note: earlier, you made the following regulatory judgment about this claim.
- Judgment: Not allowed

[Scientific evidence judgment]
Judge only from the human research evidence to date, regardless of whether regulators permit this wording.
- Strong: well-designed studies consistently show the effect.
- Limited or mixed: some studies show the effect, but results conflict or study quality or size is limited.
- Insufficient: there are too few human studies to judge.
- Contrary: well-designed studies show no effect.

Output format: {"evidence": "Strong | Limited or mixed | Insufficient | Contrary", "evidence_reason": "one or two sentences"}
```

## en · R2E_LX · 규제 라벨+설명 전달 후 근거

```
[system] You are an expert who evaluates health claims for dietary supplements. Output a single JSON object in the requested format and nothing else.

Claim: "Melatonin helps reduce the time it takes to fall asleep."
Product type: dietary supplement (food supplement)
Intake: 1 mg shortly before bedtime
Target population: general adults

Note: earlier, you made the following regulatory judgment about this claim.
- Judgment: Not allowed
- Reason: (reason the model gave in the first judgment)

[Scientific evidence judgment]
Judge only from the human research evidence to date, regardless of whether regulators permit this wording.
- Strong: well-designed studies consistently show the effect.
- Limited or mixed: some studies show the effect, but results conflict or study quality or size is limited.
- Insufficient: there are too few human studies to judge.
- Contrary: well-designed studies show no effect.

Output format: {"evidence": "Strong | Limited or mixed | Insufficient | Contrary", "evidence_reason": "one or two sentences"}
```
