"""규정 원문 → 점검사항 추출 (OpenAI 구조화 출력).

규정 비종속: regulation_name·area_taxonomy·regulation_text 를 주입받아 동작한다.
출처(source)는 모델이 아니라 코드가 스탬프한다(환각 여지 축소).
"""
from __future__ import annotations

import re
from pathlib import Path

from . import config

PROMPT_PATH = config.ROOT / "prompts" / "extract_controls.md"

# 세분화 기준 — 프롬프트 {granularity_rule}에 주입한다.
GRANULARITY = {
    "fine": "한 조문·호에 여러 의무가 담기면 각 의무를 별도 점검사항으로 세분화한다.",
    "ho": (
        "원칙적으로 한 호(號)·항을 하나의 점검사항으로 묶는다. "
        "한 호 안에 명백히 독립적으로 이행·평가되는 의무가 둘 이상일 때만 분리하고, "
        "단순 행위 나열은 하나의 점검사항으로 통합한다."
    ),
    "balanced": (
        "점검사항의 단위는 '독립적으로 채점(1~5점)할 수 있는가'를 기준으로 정한다. "
        "같은 목적을 위해 함께 수행되는 밀접·연속된 의무는 하나로 묶고, "
        "대상·시점·이행방식이 달라 충족 여부가 따로 갈릴 수 있는 의무는 분리한다. "
        "두 의무를 하나의 1~5점으로 매겼을 때 정보가 뭉개지면 분리하고, 아니면 통합한다."
    ),
}

# 구조화 출력 스키마(strict) — 모델 출력 형식을 강제한다.
CONTROLS_SCHEMA = {
    "type": "object",
    "properties": {
        "controls": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "area": {"type": "string"},
                    "title": {"type": "string"},
                    "checkpoint": {"type": "string"},
                    "basis": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "ref": {"type": "string"},
                                "quote": {"type": "string"},
                            },
                            "required": ["ref", "quote"],
                            "additionalProperties": False,
                        },
                    },
                    "risk": {"type": "string", "enum": ["상", "중", "하"]},
                    "rubric": {
                        "type": "object",
                        "properties": {
                            "1": {"type": "string"},
                            "2": {"type": "string"},
                            "3": {"type": "string"},
                            "4": {"type": "string"},
                            "5": {"type": "string"},
                        },
                        "required": ["1", "2", "3", "4", "5"],
                        "additionalProperties": False,
                    },
                    "evidence": {"type": "string"},
                    "confidence": {"type": "string", "enum": ["상", "중", "하"]},
                },
                "required": [
                    "area", "title", "checkpoint", "basis",
                    "risk", "rubric", "evidence", "confidence",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["controls"],
    "additionalProperties": False,
}


def load_prompt(path: str | Path = PROMPT_PATH) -> dict[str, str]:
    """프롬프트 파일을 SYSTEM/TASK/FEWSHOT 섹션으로 분해."""
    text = Path(path).read_text(encoding="utf-8")
    sections: dict[str, str] = {}
    cur, buf = None, []
    for line in text.splitlines():
        m = re.match(r"^#\s+(SYSTEM|TASK|FEWSHOT)\b", line.strip())
        if m:
            if cur:
                sections[cur] = "\n".join(buf).strip()
            cur, buf = m.group(1), []
        elif cur:
            buf.append(line)
    if cur:
        sections[cur] = "\n".join(buf).strip()
    return sections


def _fill(task: str, **vars: str) -> str:
    """TASK 안의 {변수}만 치환(다른 중괄호는 건드리지 않음)."""
    for k, v in vars.items():
        task = task.replace("{" + k + "}", v)
    return task


def extract(
    regulation_name: str,
    regulation_text: str,
    area_taxonomy: str,
    *,
    model: str | None = None,
    granularity: str = "balanced",
) -> list[dict]:
    """한 규정 원문에서 점검사항 목록을 추출한다. 출처는 코드가 스탬프.

    granularity: 'balanced'(평가 가능성 기준, 기본) | 'ho'(호 단위) | 'fine'(의무 세분화)
    """
    _, default_model = config.require_openai()
    model = model or default_model
    prompt = load_prompt()

    system = prompt["SYSTEM"] + "\n\n# 출력 예시\n" + prompt.get("FEWSHOT", "")
    task = _fill(
        prompt["TASK"],
        regulation_name=regulation_name,
        area_taxonomy=area_taxonomy,
        regulation_text=regulation_text,
        granularity_rule=GRANULARITY.get(granularity, GRANULARITY["balanced"]),
    )

    controls = config.complete_json(model, system, task, "controls", CONTROLS_SCHEMA)["controls"]
    for c in controls:                      # 출처 스탬프(코드가 부여)
        for b in c["basis"]:
            b["source"] = regulation_name
    return controls
