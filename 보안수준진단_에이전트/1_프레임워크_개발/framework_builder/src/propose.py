"""체크리스트 병합 후보 '제안' — AI가 통합 가능 후보를 찾아 제안만 한다(적용 X).

설계 판단(dev_note): 통합형 병합은 손실 위험 → "AI 제안 → 사람 승인 → 커버리지 검증".
이 모듈은 그중 'AI 제안' 단계다. 자동 병합(merge.py)과 달리 적극적으로 후보를 찾되,
각 후보에 통합 근거·신뢰도·통합 시 잃을 차이(주의)를 붙여 사람이 판단하게 한다.

규정 비종속: 점검질문 텍스트만 보고 판단(규정명·컬럼 의존 X).
"""
from __future__ import annotations

from pathlib import Path

from . import config

PROMPT_PATH = config.ROOT / "prompts" / "propose_merges.md"

CANDIDATES_SCHEMA = {
    "type": "object",
    "properties": {
        "candidates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "members": {"type": "array", "items": {"type": "string"}},
                    "merged_title": {"type": "string"},
                    "reason": {"type": "string"},
                    "confidence": {"type": "string", "enum": ["상", "중", "하"]},
                    "caution": {"type": "string"},
                },
                "required": ["members", "merged_title", "reason", "confidence", "caution"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["candidates"],
    "additionalProperties": False,
}


def _ask_candidates(items: str, model: str) -> list[dict]:
    config.require_openai()
    text = Path(PROMPT_PATH).read_text(encoding="utf-8")
    system = text.split("# TASK")[0].replace("# SYSTEM", "").strip()
    task = ("# TASK" + text.split("# TASK")[1]).replace("{items}", items)
    return config.complete_json(model, system, task, "candidates", CANDIDATES_SCHEMA)["candidates"]


def propose(controls: list[dict], *, model: str | None = None) -> list[dict]:
    """한 묶음(보통 같은 영역) 안에서 통합 후보를 제안. 반환은 후보 dict 목록.

    각 후보: {members(유효 id 2+), merged_title, reason, confidence, caution}
    커버리지 보정: 존재하지 않는 id·중복 사용 id는 제거, 멤버 2개 미만 후보는 버린다.
    """
    _, default_model = config.require_openai()
    model = model or default_model
    byid = {c["id"]: c for c in controls}
    items = "\n".join(
        f"- {c['id']} [{c['area']}] {c['title']}: {c['checkpoint']}" for c in controls
    )
    raw = _ask_candidates(items, model)

    out, seen = [], set()
    for cand in raw:
        members = [i for i in cand.get("members", []) if i in byid and i not in seen]
        if len(members) < 2:
            continue
        seen.update(members)
        out.append({
            "members": members,
            "merged_title": cand.get("merged_title", "").strip(),
            "reason": cand.get("reason", "").strip(),
            "confidence": cand.get("confidence", "중").strip(),
            "caution": cand.get("caution", "").strip() or "없음",
        })
    return out


def propose_by_area(controls: list[dict], *, model: str | None = None, log=print) -> list[dict]:
    """영역별로 나눠 후보를 제안 — 같은 의무는 보통 같은 영역이라 후보가 잘 잡힌다.

    반환: 각 후보에 'area'를 붙인 dict 목록.
    """
    from collections import OrderedDict

    groups: "OrderedDict[str, list]" = OrderedDict()
    for c in controls:
        groups.setdefault(c["area"], []).append(c)

    out: list[dict] = []
    for area, cs in groups.items():
        if len(cs) <= 1:
            log(f"  [{area}] {len(cs)}개 — 후보 없음")
            continue
        cands = propose(cs, model=model)
        merges = sum(len(c["members"]) - 1 for c in cands)
        log(f"  [{area}] {len(cs)}개 → 후보 {len(cands)}건 (통합 시 -{merges})")
        for c in cands:
            out.append({"area": area, **c})
    return out
