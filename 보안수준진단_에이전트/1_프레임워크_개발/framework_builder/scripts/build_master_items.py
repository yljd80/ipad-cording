"""현황 마스터 개선 ① — 통제에서 '규정 중립 공통 현황 항목' 추출 → master_items.yaml + xlsx.

도메인별로 통제를 평가하기 위한 공통 현황 항목을 도출(항목 ↔ 통제 N:M 매핑, 규정 매핑 포함).
controls.yaml은 읽기만(비파괴).

사용: python3 scripts/build_master_items.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml
from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import config, master_items, styles  # noqa: E402

CONTROLS = config.ROOT / "data" / "controls.yaml"
AREAS = config.ROOT / "data" / "areas.yaml"
OUT_YAML = config.ROOT / "data" / "master_items.yaml"
OUT_XLSX = config.ROOT / "build" / "현황항목_공통_규정중립.xlsx"


def main() -> None:
    config.require_openai()
    controls = yaml.safe_load(CONTROLS.read_text(encoding="utf-8"))
    areas = yaml.safe_load(AREAS.read_text(encoding="utf-8"))
    codemap = {a["name"]: a["code"] for a in areas}
    print(f"공통 현황 항목 추출: 통제 {len(controls)}개 (도메인별)\n")

    items = master_items.build_by_area(controls, codemap)

    OUT_YAML.write_text(yaml.safe_dump(items, allow_unicode=True, sort_keys=False, width=100),
                        encoding="utf-8")

    # xlsx — 규정 컬럼은 데이터에 등장하는 규정만큼 '동적 생성'(규정 비종속)
    reg_names = sorted({src for it in items for src in it["regs"]})
    wb = Workbook()
    ws = wb.active
    ws.title = "공통현황항목"
    base_cols = [("항목ID", 9), ("도메인", 16), ("현황 항목(규정 중립)", 50), ("수집방식", 9),
                 ("기대 증빙", 28), ("적용 통제수", 9), ("적용 통제", 26)]
    cols = base_cols + [(name, 18) for name in reg_names]   # 규정마다 매핑 컬럼
    for j, (h, _) in enumerate(cols, start=1):
        styles.style_header_cell(ws.cell(row=1, column=j, value=h))
    for i, it in enumerate(items, start=2):
        row = [it["id"], it["domain"], it["item"], it["collection"], it["evidence"],
               len(it["controls"]), ", ".join(it["controls"])]
        row += [", ".join(it["regs"].get(name, [])) for name in reg_names]
        for j, v in enumerate(row, start=1):
            c = ws.cell(row=i, column=j, value=v)
            c.alignment = styles.WRAP
            c.border = styles.BORDER
    styles.set_widths(ws, [w for _, w in cols])
    ws.freeze_panes = "A2"
    OUT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(OUT_XLSX))

    # 통계
    n_ctrl = len(controls)
    by = {}
    for it in items:
        by[it["collection"]] = by.get(it["collection"], 0) + 1
    multi = sum(1 for it in items if len(it["controls"]) > 1)
    avg = sum(len(it["controls"]) for it in items) / len(items) if items else 0
    print(f"\n저장: {OUT_YAML.relative_to(config.ROOT)} · {OUT_XLSX.relative_to(config.ROOT)}")
    print(f"  통제 {n_ctrl} → 공통 현황 항목 {len(items)}개 (감축 {1 - len(items)/n_ctrl:.0%})")
    print(f"  수집방식: " + " · ".join(f"{k} {v}" for k, v in by.items()))
    print(f"  복수 통제 적용(공통) 항목: {multi}개 · 항목당 평균 통제 {avg:.1f}개")


if __name__ == "__main__":
    main()
