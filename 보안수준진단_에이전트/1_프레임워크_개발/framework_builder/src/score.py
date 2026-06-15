"""통제 채점 (④) — 점검질문 + 루브릭(1~5) + 수집된 회사 현황 → 1~5점 + 사유.

여기서 '현황(규정 중립)'과 '루브릭(규정별 채점기준)'이 합쳐진다(설계상 분리해 둔 것).
환각 방지: 현황 근거가 불충분하면 '미평가'(추측 점수 금지). 규정 비종속.
"""
from __future__ import annotations

from pathlib import Path

from . import config

PROMPT_PATH = config.ROOT / "prompts" / "score_control.md"

SCORE_SCHEMA = {
    "type": "object",
    "properties": {
        "score": {"type": "string", "enum": ["1", "2", "3", "4", "5", "미평가"]},
        "reason": {"type": "string"},
        "citation": {"type": "string"},
        "confidence": {"type": "string", "enum": ["상", "중", "하"]},
    },
    "required": ["score", "reason", "citation", "confidence"],
    "additionalProperties": False,
}


def score_control(control: dict, evidence_text: str, *, model: str | None = None) -> dict:
    """통제 1개를 채점. control의 rubric(1~5)·checkpoint 사용."""
    _, default_model = config.require_openai()
    model = model or default_model
    rubric = control.get("rubric", {})
    rubric_text = "\n".join(f"  {k}점: {rubric.get(str(k), '')}" for k in range(1, 6))
    text = Path(PROMPT_PATH).read_text(encoding="utf-8")
    system = text.split("# TASK")[0].split("# SYSTEM", 1)[1].strip()
    task = "# TASK" + text.split("# TASK")[1]
    for k, v in {"checkpoint": control["checkpoint"], "rubric": rubric_text,
                 "evidence": evidence_text or "(수집된 관련 현황 없음)"}.items():
        task = task.replace("{" + k + "}", v)

    return config.complete_json(model, system, task, "score", SCORE_SCHEMA)
