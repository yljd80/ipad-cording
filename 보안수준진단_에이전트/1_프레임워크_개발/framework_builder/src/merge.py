"""여러 규정에서 추출된 점검사항 병합 — '같은 의무'끼리 묶어 근거를 합친다.

규정 비종속: 어떤 규정 조합이든 동작. AI는 그룹핑만, 근거 병합은 코드가 한다.
"""
from __future__ import annotations

from pathlib import Path

from . import config

PROMPT_PATH = config.ROOT / "prompts" / "merge_controls.md"

_RISK_RANK = {"상": 3, "중": 2, "하": 1}

GROUPS_SCHEMA = {
    "type": "object",
    "properties": {
        "groups": {
            "type": "array",
            "items": {"type": "array", "items": {"type": "string"}},
        }
    },
    "required": ["groups"],
    "additionalProperties": False,
}


def _ask_groups(items: str, model: str) -> list[list[str]]:
    config.require_openai()
    text = Path(PROMPT_PATH).read_text(encoding="utf-8")
    system = text.split("# TASK")[0].replace("# SYSTEM", "").strip()
    task = ("# TASK" + text.split("# TASK")[1]).replace("{items}", items)
    return config.complete_json(model, system, task, "groups", GROUPS_SCHEMA)["groups"]


def _merge_group(members: list[dict]) -> dict:
    """대표(가장 상세한 점검질문) 기준으로 합치고 근거·위험도를 통합."""
    rep = max(members, key=lambda c: len(c.get("checkpoint", "")))
    basis, seen = [], set()
    for m in members:
        for b in m.get("basis", []):
            k = (b.get("source"), b.get("ref"))
            if k not in seen:
                seen.add(k)
                basis.append(b)
    out = {k: v for k, v in rep.items() if k != "id"}
    out["basis"] = basis
    out["risk"] = max((m["risk"] for m in members), key=lambda r: _RISK_RANK.get(r, 0))
    return out


def merge(controls: list[dict], *, model: str | None = None) -> list[dict]:
    """점검사항 목록을 같은 의무끼리 병합. 반환은 병합된 목록(id 미부여)."""
    _, default_model = config.require_openai()
    model = model or default_model
    byid = {c["id"]: c for c in controls}
    items = "\n".join(
        f"- {c['id']} [{c['area']}] {c['title']}: {c['checkpoint']}" for c in controls
    )
    groups = _ask_groups(items, model)

    # 커버리지 보정: 중복 제거 + 누락은 단독 그룹으로
    final, seen = [], set()
    for g in groups:
        g = [i for i in g if i in byid and i not in seen]
        if g:
            final.append(g)
            seen.update(g)
    for i in byid:
        if i not in seen:
            final.append([i])

    return [_merge_group([byid[i] for i in g]) for g in final]


def merge_by_area(controls: list[dict], *, model: str | None = None, log=print) -> list[dict]:
    """영역별로 나눠 병합 — 큰 집합을 한 번에 묶을 때보다 정확하다.

    같은 의무는 보통 같은 영역이므로 영역 단위 병합이 중복을 잘 잡는다.
    """
    from collections import OrderedDict

    groups: "OrderedDict[str, list]" = OrderedDict()
    for c in controls:
        groups.setdefault(c["area"], []).append(c)

    out: list[dict] = []
    for area, cs in groups.items():
        merged = [_merge_group([c]) for c in cs] if len(cs) <= 1 else merge(cs, model=model)
        log(f"  [{area}] {len(cs)} → {len(merged)}")
        out += merged
    return out
