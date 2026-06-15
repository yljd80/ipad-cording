"""병합 후보 '적대적' 독립 검토 — 제안자와 다른 모델로 후보를 비판적으로 심사한다.

설계 판단(dev_note): 제안자(OPENAI_MODEL)와 검토자(OPENAI_REVIEW_MODEL)를 다른 모델로
분리해 같은 맹점을 공유하는 '자기 일관성 함정'을 줄인다. 검토자는 사람의 검토량을 줄여주는
'분류기'일 뿐, 손실 있는 통합의 최종 승인은 사람이 한다.

규정 비종속: 후보의 점검질문 텍스트만 보고 판단.
"""
from __future__ import annotations

from pathlib import Path

from . import config

PROMPT_PATH = config.ROOT / "prompts" / "review_merges.md"

VERDICTS_SCHEMA = {
    "type": "object",
    "properties": {
        "verdicts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "verdict": {"type": "string", "enum": ["승인추천", "사람확인", "거부추천"]},
                    "refute": {"type": "string"},
                    "reason": {"type": "string"},
                    "loss_risk": {"type": "string", "enum": ["상", "중", "하"]},
                },
                "required": ["id", "verdict", "refute", "reason", "loss_risk"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["verdicts"],
    "additionalProperties": False,
}


def _candidate_block(c: dict) -> str:
    """후보 1건을 검토자에게 보여줄 텍스트로."""
    return (
        f"### {c['id']}  (영역: {c['area']})\n"
        f"- 통합 제안 제목: {c['merged_title']}\n"
        f"- 포함 항목:\n    " + c["members_text"].replace("\n", "\n    ") + "\n"
        f"- 제안자 근거: {c['reason']}\n"
        f"- 제안자 주의: {c['caution']}\n"
    )


def _ask_review(candidates_text: str, model: str) -> list[dict]:
    config.require_openai()
    text = Path(PROMPT_PATH).read_text(encoding="utf-8")
    system = text.split("# TASK")[0].replace("# SYSTEM", "").strip()
    task = ("# TASK" + text.split("# TASK")[1]).replace("{candidates}", candidates_text)
    return config.complete_json(model, system, task, "verdicts", VERDICTS_SCHEMA)["verdicts"]


def classify(verdict: str, loss_risk: str) -> str:
    """판정+손실위험 → '자동안전' 또는 '사람필수'(보수적: 손실 있으면 사람).

    자동안전 = 승인추천이면서 손실위험 '하'. 그 외 전부 사람필수.
    """
    return "자동안전" if (verdict == "승인추천" and loss_risk == "하") else "사람필수"


def review_by_area(cands: list[dict], *, model: str | None = None, log=print) -> list[dict]:
    """후보를 영역별 묶음으로 검토. 각 후보 dict에 verdict/refute/reason/loss_risk/분류 추가.

    cands: 각 후보 {id, area, merged_title, members_text, reason, caution}
    """
    from collections import OrderedDict

    review_model, independent = config.review_model()
    model = model or review_model
    if not independent:
        log(f"  ⚠ 검토자 모델이 제안자와 같음({model}) — 독립성 낮음. "
            f".env의 OPENAI_REVIEW_MODEL을 다른 계열로 두는 것을 권장.")
    else:
        log(f"  검토자 모델: {model} (제안자와 분리 — 독립 검토)")

    groups: "OrderedDict[str, list]" = OrderedDict()
    for c in cands:
        groups.setdefault(c["area"], []).append(c)

    out: list[dict] = []
    for area, cs in groups.items():
        block = "\n".join(_candidate_block(c) for c in cs)
        verdicts = {v["id"]: v for v in _ask_review(block, model)}
        n_human = 0
        for c in cs:
            v = verdicts.get(c["id"], {})
            verdict = v.get("verdict", "사람확인")
            loss = v.get("loss_risk", "중")
            tier = classify(verdict, loss)
            n_human += tier == "사람필수"
            out.append({**c, "verdict": verdict, "refute": v.get("refute", ""),
                        "review_reason": v.get("reason", ""), "loss_risk": loss, "tier": tier})
        log(f"  [{area}] {len(cs)}건 검토 → 사람필수 {n_human}건")
    return out
