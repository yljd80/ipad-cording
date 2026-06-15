"""기존 controls.yaml의 루브릭만 근거 원문 기반으로 재설계(재추출 없이).

- 적용 전 controls.yaml을 data/backup/ 에 백업.
- 적용 후 build/ 에 '전후 비교' xlsx 생성(기본 루브릭 ↔ 재설계 루브릭, 레벨별).

사용: python3 scripts/build_rubrics.py
"""
from __future__ import annotations

import datetime
import sys
from pathlib import Path

import yaml
from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import checklist, config, rubric, sources, styles  # noqa: E402

CONTROLS = config.ROOT / "data" / "controls.yaml"


def write_comparison(before: dict, controls: list[dict], out_path: Path) -> None:
    """레벨별 기본↔재설계 루브릭 비교표. 통제당 5행(1~5점)."""
    wb = Workbook()
    ws = wb.active
    ws.title = "루브릭_전후비교"
    headers = ["ID", "영역", "점검항목", "점", "기본 루브릭(전)", "재설계 루브릭(후)", "변경"]
    widths = [9, 15, 22, 5, 40, 40, 7]
    for j, h in enumerate(headers, start=1):
        styles.style_header_cell(ws.cell(row=1, column=j, value=h))

    r = 2
    for c in controls:
        old = before.get(c["id"], {})
        new = c.get("rubric", {})
        for k in "12345":
            ov, nv = old.get(k, ""), new.get(k, "")
            row = [c["id"], c["area"], c["title"], k, ov, nv,
                   "변경" if ov != nv else "동일"]
            for j, v in enumerate(row, start=1):
                cell = ws.cell(row=r, column=j, value=v)
                cell.alignment = styles.WRAP
                cell.border = styles.BORDER
            r += 1
    styles.set_widths(ws, widths)
    ws.freeze_panes = "A2"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(out_path))


def main() -> None:
    config.require_openai()
    controls = yaml.safe_load(CONTROLS.read_text(encoding="utf-8"))
    date = datetime.date.today().isoformat()
    print(f"루브릭 재설계 대상 {len(controls)}개 (모델 {config.OPENAI_MODEL})")

    # 1) 백업
    backup = CONTROLS.parent / "backup" / f"controls_before_rubric_{date}.yaml"
    backup.parent.mkdir(exist_ok=True)
    backup.write_text(CONTROLS.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"백업: {backup.relative_to(config.ROOT)}")

    # 2) 적용 전 루브릭 스냅샷(in-place 갱신 전에 복사)
    before = {c["id"]: dict(c.get("rubric", {})) for c in controls}

    # 3) 재설계(in-place)
    rubric.build_all(controls, sources.chunks_by_source())

    # 4) 저장 + 체크리스트 재생성
    CONTROLS.write_text(
        yaml.safe_dump(controls, allow_unicode=True, sort_keys=False, width=100),
        encoding="utf-8",
    )
    print(f"저장: {CONTROLS.name}")
    checklist.build(config.ROOT / "data", config.ROOT / "build")

    # 5) 전후 비교표
    cmp_path = config.ROOT / "build" / f"루브릭_전후비교_{date}.xlsx"
    write_comparison(before, controls, cmp_path)
    changed = sum(1 for c in controls for k in "12345"
                  if before.get(c["id"], {}).get(k, "") != c.get("rubric", {}).get(k, ""))
    print(f"전후 비교: {cmp_path.relative_to(config.ROOT)} "
          f"(레벨 {len(controls) * 5}칸 중 {changed}칸 변경)")


if __name__ == "__main__":
    main()
