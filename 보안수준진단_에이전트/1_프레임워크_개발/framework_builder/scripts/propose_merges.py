"""병합 후보 검토표 생성 — AI가 통합 후보를 제안하고, 사람이 승인/거부할 xlsx를 만든다.

흐름: controls.yaml → (AI 영역별 후보 제안) → build/2_병합검토표.xlsx
사람이 '결정' 열에 승인/거부를 채운 뒤 scripts/apply_merges.py로 적용한다.

사용: python3 scripts/propose_merges.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import config, propose, styles  # noqa: E402

CONTROLS = config.ROOT / "data" / "controls.yaml"
OUT = config.ROOT / "build" / "2_병합검토표.xlsx"

# (헤더, 너비)
COLUMNS = [
    ("후보ID", 8),
    ("영역", 16),
    ("통제수", 7),
    ("통합 제안 제목", 24),
    ("포함 항목(현재)", 50),
    ("통합 근거", 34),
    ("신뢰도", 7),
    ("주의(통합 시 잃을 차이)", 30),
    ("결정(승인/거부)", 13),     # ← 사람이 채움
    ("비고", 18),
    ("멤버ID(자동·수정금지)", 18),  # apply가 읽음
]
DECISION_COL = 9
MEMBERS_COL = 11


def _members_text(members: list[str], byid: dict) -> str:
    return "\n".join(f"[{i}] {byid[i]['checkpoint']}" for i in members)


def main() -> None:
    config.require_openai()
    controls = yaml.safe_load(CONTROLS.read_text(encoding="utf-8"))
    byid = {c["id"]: c for c in controls}
    print(f"후보 제안 대상 {len(controls)}개 (영역별)\n")

    cands = propose.propose_by_area(controls)

    wb = Workbook()
    ws = wb.active
    ws.title = "병합검토표"

    for j, (name, _) in enumerate(COLUMNS, start=1):
        styles.style_header_cell(ws.cell(row=1, column=j, value=name))

    total_reduction = 0
    for i, cand in enumerate(cands, start=2):
        members = cand["members"]
        total_reduction += len(members) - 1
        row = [
            f"M-{i - 1:03d}",
            cand["area"],
            len(members),
            cand["merged_title"],
            _members_text(members, byid),
            cand["reason"],
            cand["confidence"],
            cand["caution"],
            "",                       # 결정(빈칸)
            "",                       # 비고
            ",".join(members),        # 멤버ID(자동)
        ]
        for j, val in enumerate(row, start=1):
            cell = ws.cell(row=i, column=j, value=val)
            cell.alignment = styles.WRAP
            cell.border = styles.BORDER

    # 결정 열 드롭다운(승인/거부/보류)
    dv = DataValidation(type="list", formula1='"승인,거부,보류"', allow_blank=True)
    ws.add_data_validation(dv)
    last = len(cands) + 1
    if last >= 2:
        dv.add(f"{ws.cell(row=2, column=DECISION_COL).coordinate}:"
               f"{ws.cell(row=last, column=DECISION_COL).coordinate}")

    styles.set_widths(ws, [w for _, w in COLUMNS])
    ws.column_dimensions[get_column_letter(MEMBERS_COL)].hidden = True
    ws.freeze_panes = "A2"
    ws.row_dimensions[1].height = 28

    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(OUT))

    involved = sum(len(c["members"]) for c in cands)
    by_conf = {"상": 0, "중": 0, "하": 0}
    red_conf = {"상": 0, "중": 0, "하": 0}
    for c in cands:
        by_conf[c["confidence"]] = by_conf.get(c["confidence"], 0) + 1
        red_conf[c["confidence"]] = red_conf.get(c["confidence"], 0) + len(c["members"]) - 1

    print(f"\n저장: {OUT.name}")
    print(f"  후보 {len(cands)}건 · 관련 통제 {involved}개")
    print(f"  전부 승인 시: {len(controls)} → {len(controls) - total_reduction}개 (-{total_reduction})")
    print(f"  신뢰도별 후보(통합감소): "
          f"상 {by_conf['상']}(-{red_conf['상']}) · "
          f"중 {by_conf['중']}(-{red_conf['중']}) · "
          f"하 {by_conf['하']}(-{red_conf['하']})")
    print("\n다음: 검토표의 '결정' 열에 승인/거부 입력 → python3 scripts/apply_merges.py")


if __name__ == "__main__":
    main()
