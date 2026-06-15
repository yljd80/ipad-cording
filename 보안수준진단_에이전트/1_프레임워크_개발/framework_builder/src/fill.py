"""증빙 자동채움 — 제출 증빙을 읽고 한 '현황 사실'의 충족 여부를 판정.

설계: 증빙확인 사실은 담당자가 타이핑하지 않고 증빙문서 제출 → AI가 읽어 채운다.
환각 방지: 증빙에 있는 내용만 근거. 없으면 '근거불충분'으로 담당자에게 넘긴다(지어내지 않음).
규정 비종속.
"""
from __future__ import annotations

from pathlib import Path

from . import config

PROMPT_PATH = config.ROOT / "prompts" / "fill_fact.md"

FILL_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["충족", "부분충족", "미충족", "근거불충분"]},
        "finding": {"type": "string"},
        "citation": {"type": "string"},
        "confidence": {"type": "string", "enum": ["상", "중", "하"]},
    },
    "required": ["status", "finding", "citation", "confidence"],
    "additionalProperties": False,
}


def fill_fact(fact: dict, evidence_text: str, *, model: str | None = None) -> dict:
    """현황 사실 1건을 증빙으로 채운다. fact는 {fact, evidence, ...}."""
    _, default_model = config.require_openai()
    model = model or default_model
    text = Path(PROMPT_PATH).read_text(encoding="utf-8")
    system = text.split("# TASK")[0].split("# SYSTEM", 1)[1].strip()
    task = "# TASK" + text.split("# TASK")[1]
    for k, v in {"fact": fact.get("fact", ""), "evidence": fact.get("evidence", ""),
                 "evidence_text": evidence_text}.items():
        task = task.replace("{" + k + "}", v)

    return config.complete_json(model, system, task, "fill", FILL_SCHEMA)
