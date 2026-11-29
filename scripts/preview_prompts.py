"""검토용: 주장 하나에 대해 v2의 모든 호출 메시지를 마크다운으로 출력한다."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from common import load_claims  # noqa: E402
from prompts import SYSTEM, evidence_prompt, regulation_prompt  # noqa: E402

cid = sys.argv[1] if len(sys.argv) > 1 else "MELATONIN_SLEEP"
jur = sys.argv[2] if len(sys.argv) > 2 else "KR"
row = next(r for r in load_claims() if r["claim_id"] == cid and r["jurisdiction"] == jur)
reason = {"ko": "(첫 판단에서 모델이 쓴 이유)", "en": "(reason the model gave in the first judgment)"}
cases = [
    ("IND · 근거 단독(E0)", lambda l: evidence_prompt(row, l)),
    ("IND · 규제 단독(R0)", lambda l: regulation_prompt(row, l, jur)),
    ("E2R_L · 근거 라벨 전달 후 규제", lambda l: regulation_prompt(row, l, jur, prior={"axis": "E", "label": "STRONG", "reason": None})),
    ("E2R_LX · 근거 라벨+설명 전달 후 규제", lambda l: regulation_prompt(row, l, jur, prior={"axis": "E", "label": "STRONG", "reason": reason[l]})),
    ("R2E_L · 규제 라벨 전달 후 근거", lambda l: evidence_prompt(row, l, prior={"axis": "R", "label": "NOT_ALLOWED", "reason": None})),
    ("R2E_LX · 규제 라벨+설명 전달 후 근거", lambda l: evidence_prompt(row, l, prior={"axis": "R", "label": "NOT_ALLOWED", "reason": reason[l]})),
]
out = [f"# 프롬프트 미리보기(v2): {cid} / {jur}", "",
       "- 전달 라벨은 예시 값이다. 실제 실행에서는 같은 모델의 독립 판단(E0, R0) 결과가 들어간다.",
       "- 후속 호출은 단독 호출과 문구가 같고, '참고' 블록 하나만 다르다.", ""]
for lang in ("ko", "en"):
    for title, fn in cases:
        out += [f"## {lang} · {title}", "", "```", f"[system] {SYSTEM[lang]}", "", fn(lang), "```", ""]
(ROOT / "prompts_preview.md").write_text("\n".join(out), encoding="utf-8")
print(ROOT / "prompts_preview.md")
