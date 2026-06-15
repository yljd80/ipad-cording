"""공통 현황 항목 추출 — 통제(체크리스트)에서 '규정 중립' 회사 현황 항목을 도메인별로 도출.

설계(현황 마스터 개선 ①): 통제마다 사실을 뽑던 방식(규정 종속·과다)을 버리고,
도메인별로 통제들을 평가하기 위한 '공통 현황 항목'을 도출한다. 항목은 규정 중립이라
다른 감독규정 체크리스트에도 재사용 가능. 항목 ↔ 통제는 N:M 매핑.
"""
from __future__ import annotations

from pathlib import Path

from . import config

PROMPT_PATH = config.ROOT / "prompts" / "extract_master_items.md"

ITEMS_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "item": {"type": "string"},
                    "collection": {"type": "string", "enum": ["담당자입력", "증빙확인"]},
                    "evidence": {"type": "string"},
                    "controls": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["item", "collection", "evidence", "controls"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}


def _ask_items(domain: str, controls_text: str, model: str) -> list[dict]:
    config.require_openai()
    text = Path(PROMPT_PATH).read_text(encoding="utf-8")
    system = text.split("# TASK")[0].replace("# SYSTEM", "").strip()
    task = ("# TASK" + text.split("# TASK")[1]).replace("{domain}", domain).replace(
        "{controls}", controls_text)
    return config.complete_json(model, system, task, "items", ITEMS_SCHEMA)["items"]


def _regs_of(control: dict) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for b in control.get("basis", []):
        out.setdefault(b.get("source", ""), []).append(b.get("ref", ""))
    return out


def build_by_area(controls: list[dict], codemap: dict[str, str],
                  *, model: str | None = None, log=print) -> list[dict]:
    """도메인(영역)별로 공통 현황 항목 도출 + 통제 매핑·규정 매핑·커버리지 보정.

    반환: [{id, domain, item, collection, evidence, controls, regs}]
    """
    from collections import OrderedDict

    _, default_model = config.require_openai()
    model = model or default_model
    byid = {c["id"]: c for c in controls}

    groups: "OrderedDict[str, list]" = OrderedDict()
    for c in controls:
        groups.setdefault(c["area"], []).append(c)

    out: list[dict] = []
    for area, cs in groups.items():
        code = codemap.get(area, "ET")
        ctrl_text = "\n".join(f"- {c['id']} [{c['title']}]: {c['checkpoint']}" for c in cs)
        raw = _ask_items(area, ctrl_text, model)

        area_ids = {c["id"] for c in cs}
        covered: set[str] = set()
        seq = 0
        for it in raw:
            ctrls = [c for c in it.get("controls", []) if c in area_ids]
            if not ctrls:
                continue
            seq += 1
            covered.update(ctrls)
            regs: dict[str, list[str]] = {}
            for cid in ctrls:
                for src, refs in _regs_of(byid[cid]).items():
                    regs.setdefault(src, [])
                    regs[src] += [r for r in refs if r not in regs[src]]
            out.append({"id": f"{code}-H{seq:02d}", "domain": area,
                        "item": it["item"].strip(), "collection": it["collection"].strip(),
                        "evidence": it.get("evidence", "").strip(),
                        "controls": sorted(ctrls), "regs": regs})

        # 커버리지 보정: 어느 항목에도 안 잡힌 통제 → 단독 항목(담당자입력)
        for cid in sorted(area_ids - covered):
            seq += 1
            c = byid[cid]
            out.append({"id": f"{code}-H{seq:02d}", "domain": area,
                        "item": f"[보완] {c['title']} 현황", "collection": "담당자입력",
                        "evidence": c.get("evidence", ""), "controls": [cid],
                        "regs": _regs_of(c)})
        log(f"  [{area}] 통제 {len(cs)} → 현황항목 {seq} (미커버 {len(area_ids - covered)})")
    return out
