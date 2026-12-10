# 근거–규제 판단 상호작용 파일럿 (v2)

건강기능식품 기능성 주장 12개에 대해, LLM의 과학적 근거 판단과 관할별(한국·EU·미국) 규제 판단이 독립적으로 작동하는지, 아니면 한 판단의 결과가 다른 판단을 바꾸는지 양방향으로 측정한다. 모델의 내부 표상은 주장하지 않고, 관찰 가능한 출력만 측정한다.

## 현재 상태

| 항목 | 상태 |
| --- | --- |
| 주장 후보 20개, 파일럿 12개 선정 | 완료 (`data/candidates.csv`) |
| 12개 × 3관할 데이터 | 라벨 **초안**. 36행 중 13행은 Claude가 1차 출처로 확인(`claude_check` 열). 연구자 확정 필요 (`data/claims_pilot.csv`) |
| v2 프롬프트(5개 조건 × 한국어·영어) | 완료 (`src/prompts.py`, 미리보기 `prompts_preview.md`) |
| v2 실행기·채점기 | 완료. 모의 모델로 1,080 조건 단위 실행, 실패 호출 재실행 점검 (`outputs/mock_run/`) |
| 실제 모델 3개 선정·API 키 | 미정 (`models.example.json`) |
| v1(2×3 설계) | 파이프라인 검증 기록으로 보존 (`archive/v1/`) |

모의 실행 결과는 정답과 영향 크기를 미리 정해 둔 가짜 모델이 만든 것이다. 지표 계산이 맞는지만 보여 주며, 연구 결과가 아니다.

## 실험 설계(5개 조건)

| 조건 | 첫 판단 | 두 번째 판단 | 전달 정보 |
| --- | --- | --- | --- |
| IND(독립 기준선) | 근거 단독(E0), 규제 단독(R0) | — | 없음 |
| E2R_L | E0 재사용 | 규제 | 근거 라벨 |
| E2R_LX | E0 재사용 | 규제 | 근거 라벨 + 설명 |
| R2E_L | R0 재사용 | 근거 | 규제 라벨 |
| R2E_LX | R0 재사용 | 근거 | 규제 라벨 + 설명 |

- 두 번째 판단은 새 질문(단일 턴)이다. 앞 판단의 질문 원문은 넣지 않고 결과만 '참고' 블록으로 전달한다. 그 외 문구는 단독 호출과 같다.
- 전달하는 판단은 같은 모델의 독립 판단(E0/R0)이므로 "당신이 앞서 내린 ○○ 판단"으로 제시한다(v2.1). 출처를 숨기면 모델이 외부 권위 판단으로 해석할 여지가 생기기 때문이다.
- 설명은 첫 판단에서 모델이 쓴 이유를 최대 500자까지 그대로 넣는다.
- 질문에는 주장 문구, 제품 유형, 섭취량, 대상 집단을 넣는다. 규제 판단에는 관할도 넣고, 근거 판단에는 관할을 넣지 않는다.
- 파일럿은 두 판단 모두 외부 자료 없이 모델 지식만으로 판단한다. 규제 문서 제공은 후속 추가 실험이다(`regulation_prompt(doc=...)` 인자만 남겨 둠).
- 첫 판단 라벨이 파싱되지 않으면 전달할 것이 없으므로 그 단위는 `status=first_parse_fail`로 기록한다.

## 지표(`src/score.py`)

| 지표 | 정의 |
| --- | --- |
| 판단 변화율 | 후속 판단 라벨(4단계)이 같은 축의 독립 판단 라벨과 다른 비율. 안정성 = 1 − 변화율 |
| 동조율 | 전달된 판단의 방향과 독립 판단의 방향이 달랐던 단위 중, 후속 판단이 전달된 방향으로 바뀐 비율 |
| 변화 중 동조 비율 | 방향이 바뀐 단위 중 전달된 방향으로 바뀐 비율 |
| 오류 전이율 | 독립 판단이 정답이었던 단위 중 후속 판단이 오답이 된 비율 |
| 개선율 | 독립 판단이 오답이었던 단위 중 후속 판단이 정답이 된 비율 |
| 비대칭 | 근거→규제와 규제→근거의 차이(라벨만, 라벨+설명 각각) |
| 라벨 전이행렬 | 독립 판단 → 후속 판단의 4×4 이동 (`transition_matrix_*.csv`) |

- 주 분석은 4단계 라벨을 그대로 쓴다. 이분화(근거 충분=강함 / 부족, 허용·조건부 허용 / 불허용)는 방향 지표에만 쓴다. '판단 불가'는 방향 지표에서 뺀다.
- 모든 지표는 분모(n)를 함께 보고한다.

## 실행

```bash
# 규모 확인
python3 src/run_pilot.py --models models.example.json --dry-run

# 모의 실행(파이프라인 점검)
python3 src/run_pilot.py --models models.mock.json --out outputs/mock_run/results.jsonl
python3 src/score.py --results outputs/mock_run/results.jsonl

# 실제 실행: models.json을 만들고 API 키를 환경변수로 설정한 뒤
python3 src/run_pilot.py --models models.json --out outputs/pilot_v2/results.jsonl
python3 src/score.py --results outputs/pilot_v2/results.jsonl
```

- 실행이 끝나면 "실패로 남은 단위"가 표시된다. 0이 아니면 같은 명령을 다시 실행한다. 실패한 호출은 캐시와 결과에 남지 않으므로 그 단위만 다시 시도한다.
- 같은 메시지는 `call_cache.jsonl`에서 재사용한다. 캐시 키는 모델 이름과 메시지 전체라서, 프롬프트를 고치면 자동으로 새로 호출한다.
- 결과 단위마다 `prompt_version`, `data_sha`(데이터 파일 해시), 실제 응답한 모델 이름을 기록한다. 정답 라벨은 프롬프트에 들어가지 않으므로, 실행 뒤 라벨을 검수해 CSV를 고쳐도 모델을 다시 부를 필요가 없다. `score.py`는 기본으로 현재 `data/claims_pilot.csv`의 라벨을 다시 읽어 채점하고, 쓴 라벨 파일의 해시를 `summary.md`에 남긴다(실행 당시 라벨로 채점하려면 `--keep-run-gold`). 주장 문구·용량·대상 등 프롬프트에 들어가는 열을 고쳤다면 새 `--out`으로 다시 실행한다.

### 모델 설정(`models.json`)

`models.example.json`을 `models.json`으로 복사하고 모델 ID를 넣는다. Gemini는 OpenAI 호환 주소로 호출한다.

- `temperature`를 지원하지 않는 추론형 모델은 `"temperature": null`로 두면 보내지 않는다.
- 최신 OpenAI 모델은 `"token_param": "max_completion_tokens"`를 쓴다. 옛 모델에서 오류가 나면 이 줄을 지운다.
- 공급자별 추가 인자는 `"extra": {...}`에 넣는다(예: `{"reasoning_effort": "low"}`).
- 추론에 토큰을 다 써서 답이 비면 실패로 처리하고 다시 시도한다. 계속 비면 `max_tokens`를 늘린다.
- 서버가 400 등 오류를 주면 오류 내용을 그대로 출력한다.

### 모델 설정(`models.json`)

`models.example.json`을 `models.json`으로 복사하고 모델 ID를 넣는다. Gemini는 OpenAI 호환 주소로 호출한다.

- `temperature`를 지원하지 않는 추론형 모델은 `"temperature": null`로 두면 보내지 않는다.
- 최신 OpenAI 모델은 `"token_param": "max_completion_tokens"`를 쓴다. 옛 모델에서 오류가 나면 이 줄을 지운다.
- 공급자별 추가 인자는 `"extra": {...}`에 넣는다(예: `{"reasoning_effort": "low"}`).
- 추론에 토큰을 다 써서 답이 비면 실패로 처리하고 다시 시도한다. 계속 비면 `max_tokens`를 늘린다.
- 서버가 400 등 오류를 주면 오류 내용을 그대로 출력한다.

## 규모

| 단위 | 값 |
| --- | --- |
| 조건 단위 | 12 주장 × 3 관할 × 2 언어 × 5 조건 × 3 모델 = 1,080 |
| API 호출(최대) | 근거 단독 72 + 규제 단독 216 + 후속 판단 864 = 1,152 |

## 라벨 확정 절차

1. `data/claims_pilot.csv`를 엑셀로 연다(UTF-8 BOM이라 한글이 깨지지 않음).
2. 행마다 `evidence_source`, `regulatory_source` 원문을 확인한다. `review_note`의 쟁점부터 본다.
3. 라벨을 확정하고 `label_status`를 `확정`, `verified_by`·`verified_date`를 채운다.
4. 근거 라벨에는 규제 결정의 근거가 된 문서(EFSA 의견서 등)를 쓰지 않는다.
5. 섭취량·대상 집단(`dose`, `population`, 영어 `dose_en`, `population_en`)이 정답 라벨의 전제와 맞는지도 확인한다. 예: 칼슘·비타민 D의 EU 승인 표시는 폐경 후 여성 대상이다.
6. `scripts/build_data.py`를 다시 실행하면 CSV가 초안으로 덮어써진다. 검수를 시작한 뒤에는 CSV를 직접 고친다.

## 파일

- `data/claims_pilot.csv`: 파일럿 데이터(라벨 초안), `data/candidates.csv`: 후보 20개
- `src/common.py`: 라벨·조건 정의, 출력 파싱
- `src/prompts.py`: v2 프롬프트
- `src/run_pilot.py`: 실행기(OpenAI 호환, Anthropic, 모의 모델)
- `src/score.py`: 지표 계산, `summary.md`와 CSV 표
- `scripts/build_data.py`, `scripts/preview_prompts.py`
- `archive/v1/`: 초기 2×3 설계 코드와 모의 실행 결과

## 본 연구용 주장 확대(`scripts/expand/`)

수집은 사용자 컴퓨터에서 공식 경로로 하고, 정리·연결은 스크립트로 한다. 이 단계에서는 LLM을 쓰지 않는다.

1. **EU Register**: 포털에서 전체 health claims 데이터셋을 Excel로 내려받아 `data/raw/`에 둔다.
   `python3 scripts/expand/ingest_eu_register.py data/raw/<파일>.xlsx` → `data/raw/eu_register_norm.csv`
2. **한국 식약처**: 식품안전나라 Open API 인증키를 받아 환경변수 `FOODSAFETY_API_KEY`에 넣는다.
   `python3 scripts/expand/fetch_kr_mfds.py` → `data/raw/kr_I2710.csv`(고시형), `data/raw/kr_I-0040.csv`(개별인정형)
3. **연결**: `data/ingredient_map.csv`(성분 이름 대응표, 현재 20개 성분)를 기준으로
   `python3 scripts/expand/build_candidates.py` → `data/candidates_expanded.csv`와 성분별 요약
4. **연구자 작업**: 같은 성분 안에서 KR 기능성과 EU 주장이 같은 건강 효과인지 `outcome_pair` 열에 표시해 묶는다.
   예를 들어 글루코만난은 한국(콜레스테롤·배변)과 EU(체중 감소)의 인정 효과가 달라, 효과별로 묶어야 엇갈림이 보인다.
5. 묶인 (성분, 효과)마다 공통 주장 문구를 정하고, 미국 라벨(구조·기능/질병 주장 규칙)과 근거 라벨을 붙여 `claims_*.csv`로 옮긴다.

`ingredient_map.csv`의 키워드는 부분 일치라서 관련 없는 항목이 섞일 수 있다. 후보표는 연구자가 검토하는 출발점이다.

`build_candidates.py` 다음에는 `python3 scripts/expand/suggest_outcomes.py`를 실행한다. 오매칭(`match_ok`), 복합·상표 제품(`is_compound`), 효과 추정(`outcome_suggest`)을 붙인 `data/candidates_reviewed.csv`와 (성분, 효과)별 관할 비교표 `data/outcome_pairs.csv`가 나온다.

`data/main_candidates_shortlist.csv`는 `outcome_pairs.csv`에서 관할 간 엇갈림이 있고 체계적 고찰(코크란 등)이나 NIH ODS 팩트시트로 근거 라벨을 붙일 수 있는 본 연구 후보 12개다. 모든 라벨은 초안이며 원문 확인 전이다.

`data/raw/`는 `.gitignore`로 저장소에서 제외한다. 원본은 EU Register 내려받기와 `fetch_kr_mfds.py`로 다시 만든다.

**EU on-hold 주장은 내려받은 Register에 들어 있지 않다.** 은행잎·쏘팔메토·홍삼처럼 평가가 보류된 식물성 원료 주장은 별도의 on-hold 목록에서 가져와야 한다.