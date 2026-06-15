"""다중 규정 파이프라인 — 배치 추출 → 병합 → (루브릭) → controls.yaml → 체크리스트.

규정 비종속: 규정 목록은 src/sources.py 의 SOURCES.
옵션: --skip-rubric  (루브릭 단계 생략 — 추출+병합만, 저렴하게 커버리지 확인)
"""
from __future__ import annotations

import datetime
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import checklist, config, extract, merge, publish, rubric, sources, verify  # noqa: E402

OUT_PATH = config.ROOT / "data" / "controls.yaml"
BATCH = {"prose": 5, "table": 8}     # 한 추출 호출당 청크 수


def batched(seq: list, n: int):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def main() -> None:
    skip_rubric = "--skip-rubric" in sys.argv
    config.require_openai()
    areas = yaml.safe_load((config.ROOT / "data" / "areas.yaml").read_text(encoding="utf-8"))
    area_taxonomy = "\n".join(f"- {a['name']}" for a in areas)
    codemap = {a["name"]: a["code"] for a in areas}

    # 1) 규정별 배치 추출 + 근거검증
    all_controls: list[dict] = []
    seq = 0
    for src in sources.SOURCES:
        chunks = sources.load_source_chunks(src)
        size = BATCH.get(src["kind"], 6)
        batches = list(batched(chunks, size))
        print(f"[{src['name']}] {len(chunks)}청크 → {len(batches)}배치 추출…")
        for bi, batch in enumerate(batches, 1):
            text = "\n\n".join(c.body for c in batch)
            controls = extract.extract(src["name"], text, area_taxonomy)
            verify.verify_quotes(controls, text)
            for c in controls:
                seq += 1
                c["id"] = f"T{seq:04d}"          # 병합용 임시 ID
            all_controls += controls
            print(f"  배치 {bi}/{len(batches)}: +{len(controls)}개 (누적 {len(all_controls)})")

    # 2) 병합 (영역별 — 대규모를 한 번에 묶지 않음)
    print(f"\n병합 중… (총 {len(all_controls)}개, 영역별)")
    merged = merge.merge_by_area(all_controls)
    print(f"  → {len(merged)}개로 통합")

    # 3) 루브릭 재설계 (옵션)
    if skip_rubric:
        print("루브릭 단계 생략(--skip-rubric)")
    else:
        print("루브릭 재설계 중…")
        rubric.build_all(merged, sources.chunks_by_source())

    # 4) 영역기반 ID + 저장
    counters: dict[str, int] = {}
    for c in merged:
        code = codemap.get(c["area"], "ET")
        counters[code] = counters.get(code, 0) + 1
        c["id"] = f"{code}-{counters[code]:02d}"
    merged.sort(key=lambda c: c["id"])
    ordered = [{"id": c.pop("id"), **c} for c in merged]
    OUT_PATH.write_text(
        yaml.safe_dump(ordered, allow_unicode=True, sort_keys=False, width=100),
        encoding="utf-8",
    )
    print(f"저장: {OUT_PATH.name} ({len(ordered)}개)")
    checklist.build(config.ROOT / "data", config.ROOT / "build")

    gen_date = datetime.date.today().isoformat()
    note = (f"전체 파이프라인 산출(추출→병합→{'루브릭' if not skip_rubric else '루브릭 생략'}). "
            f"통제 {len(ordered)}개.")
    out = publish.publish(n_controls=len(ordered), gen_date=gen_date, note=note)
    print(f"산출물 발행: {out.relative_to(config.ROOT.parent)}")


if __name__ == "__main__":
    main()
