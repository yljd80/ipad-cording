"""루브릭 빌더 — 통제별로 근거 원문 전체를 모아 1~5점 기준을 종합 재설계한다.

규정 비종속: '요구사항 원문 텍스트'만 입력으로 받는다(컬럼명·규정명에 의존하지 않음).
추출·병합 이후 단계에서 호출한다.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import config

PROMPT_PATH = config.ROOT / "prompts" / "build_rubric.md"

RUBRIC_SCHEMA = {
    "type": "object",
    "properties": {
        "rubric": {
            "type": "object",
            "properties": {k: {"type": "string"} for k in "12345"},
            "required": list("12345"),
            "additionalProperties": False,
        }
    },
    "required": ["rubric"],
    "additionalProperties": False,
}


def resolve_sources(control: dict, chunks_by_source: dict[str, list]) -> list[str]:
    """basis마다 '그 의무에 해당하는' 근거 원문을 모은다 — 양식 비종속.

    - 청크 ref가 basis ref와 **정확히 일치** → 그 청크 본문 전체
      (예: 표 1행 = 인증기준+확인사항 전체)
    - 청크가 basis보다 **광범위**(조 전체 등) → basis의 **인용문**(해당 의무)만
    - 둘 다 없으면 관련(상위) 청크 본문 (최후 수단)
    → 법령/표/문서 등 양식이 달라져도 통제별 스코프가 유지된다.
    """
    texts, seen = [], set()
    for b in control.get("basis", []):
        ref = (b.get("ref") or "").strip()
        chunks = chunks_by_source.get(b.get("source", ""), [])
        exact = next((ch for ch in chunks if ch.ref == ref), None)
        if exact:
            text = exact.body
        elif (b.get("quote") or "").strip():
            text = b["quote"].strip()
        else:
            parent = next((ch for ch in chunks if ref and ref.startswith(ch.ref)), None)
            text = parent.body if parent else ""
        if text and text not in seen:
            seen.add(text)
            texts.append(text)
    return texts


def build_one(control: dict, sources: list[str], *, model: str | None = None) -> dict:
    """통제 1개의 1~5점 루브릭을 근거 원문으로 생성해 반환."""
    _, default_model = config.require_openai()
    model = model or default_model
    text = Path(PROMPT_PATH).read_text(encoding="utf-8")
    system = text.split("# TASK")[0].split("# SYSTEM", 1)[1].strip()
    task = ("# TASK" + text.split("# TASK")[1])
    for k, v in {
        "area": control["area"], "title": control["title"],
        "checkpoint": control["checkpoint"],
        "sources": "\n\n".join(f"- {s}" for s in sources) or "(근거 원문 없음)",
    }.items():
        task = task.replace("{" + k + "}", v)

    return config.complete_json(model, system, task, "rubric", RUBRIC_SCHEMA)["rubric"]


def build_all(controls: list[dict], chunks_by_source: dict[str, list],
              *, model: str | None = None, workers: int = 5, log=print) -> None:
    """전 통제의 루브릭을 근거 원문 기반으로 재설계(병렬). in-place 갱신."""
    def work(c: dict) -> str:
        c["rubric"] = build_one(c, resolve_sources(c, chunks_by_source), model=model)
        return c["id"]

    done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for cid in ex.map(work, controls):
            done += 1
            log(f"  루브릭 {done}/{len(controls)} 완료 ({cid})")
