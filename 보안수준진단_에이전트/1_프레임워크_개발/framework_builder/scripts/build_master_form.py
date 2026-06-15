"""현황 마스터 개선 ② — 공통 현황 항목(master_items.yaml) → 담당자 입력 양식 발행.

규정 비종속: 규정 매핑 컬럼은 데이터에 등장하는 규정만큼 '동적 생성'.
양식 = 안내 + 현황 입력(항목별). 수집방식별로 강조:
  담당자입력 = 사람이 직접 기술 / 증빙확인 = 증빙 제출 시 AI 자동채움(위치만 기재).

사용: python3 scripts/build_master_form.py
"""
from __future__ import annotations

import datetime
import sys
from pathlib import Path

import yaml
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import config, publish, styles  # noqa: E402

ITEMS = config.ROOT / "data" / "master_items.yaml"
OUT_DIR = config.ROOT.parent / "산출물"

FILL_OPERATOR = PatternFill("solid", fgColor="FCE4D6")  # 담당자입력 강조(주황)
FILL_EVIDENCE = PatternFill("solid", fgColor="E2EFDA")  # 증빙확인(연녹)
FILL_INPUT = PatternFill("solid", fgColor="FFF2CC")     # [작성] 칸(노랑)


def _guide(wb, items, date):
    ws = wb.create_sheet("안내", 0)
    ws.column_dimensions["A"].width = 18
    ws.column_dimensions["B"].width = 92
    ws.cell(row=1, column=1, value="현황 마스터 — 작성 안내").font = Font(bold=True, size=13)
    n_op = sum(1 for it in items if it["collection"] == "담당자입력")
    n_ev = len(items) - n_op
    n_ctrl = len({c for it in items for c in it["controls"]})
    rows = [
        ("목적", "회사 보안 현황을 한 번 수집해, 여러 감독규정 진단(체크리스트)에 공통으로 사용한다."),
        ("생성일자", date),
        ("규정 비종속", "이 현황 항목은 특정 규정에 묶이지 않음. 한 번 채우면 전금감·ISMS 등 여러 규정 진단에 재사용."),
        ("작성 방법", "노란 '[작성]' 칸을 채운다."),
        ("", "· 수집방식=담당자입력: 회사 고유 현황이라 직접 기술(소수)."),
        ("", "· 수집방식=증빙확인: 증빙 제출 시 AI가 채움. 증빙 보유여부·위치만 적어도 됨."),
        ("", "· 모르면 '미확인'으로 두고 비우지 말 것(추측 금지)."),
        ("항목 수", f"총 {len(items)}개 (담당자입력 {n_op} · 증빙확인 {n_ev}) — 통제 {n_ctrl}개 평가에 사용"),
    ]
    for r, (k, v) in enumerate(rows, start=3):
        a = ws.cell(row=r, column=1, value=k)
        if k:
            a.font = styles.HEADER_FONT
            a.fill = styles.HEADER_FILL
            a.alignment = styles.CENTER
        ws.cell(row=r, column=2, value=v).alignment = styles.WRAP
    r0 = len(rows) + 4
    ws.cell(row=r0, column=1, value="적용 준거기준").font = Font(bold=True)
    for i, s in enumerate(publish._read_applied_standards(), start=r0 + 1):
        ver = s["version"] if "확인" not in s["version"] else "미확인"
        ws.cell(row=i, column=1, value=s["id"]).border = styles.BORDER
        ws.cell(row=i, column=2, value=f"{s['name']} (버전 {ver})").border = styles.BORDER


def main() -> None:
    items = yaml.safe_load(ITEMS.read_text(encoding="utf-8"))
    date = datetime.date.today().isoformat()
    reg_names = sorted({src for it in items for src in it["regs"]})  # 규정 동적

    wb = Workbook()
    wb.remove(wb.active)
    ws = wb.create_sheet("현황마스터")

    base = ["항목ID", "도메인", "현황 항목", "수집방식", "기대 증빙",
            "[작성]현황/적용 내용", "[작성]증빙 보유·위치", "[작성]담당자"]
    headers = base + reg_names
    widths = [9, 15, 46, 9, 26, 30, 22, 12] + [18] * len(reg_names)
    for j, h in enumerate(headers, start=1):
        styles.style_header_cell(ws.cell(row=1, column=j, value=h))

    input_cols = {6, 7, 8}
    for i, it in enumerate(items, start=2):
        row = [it["id"], it["domain"], it["item"], it["collection"], it["evidence"], "", "", ""]
        row += [", ".join(it["regs"].get(n, [])) for n in reg_names]
        for j, v in enumerate(row, start=1):
            c = ws.cell(row=i, column=j, value=v)
            c.alignment = styles.WRAP
            c.border = styles.BORDER
            if j in input_cols:
                c.fill = FILL_INPUT
        # 수집방식 셀 색으로 담당자입력/증빙확인 구분
        ws.cell(row=i, column=4).fill = (
            FILL_OPERATOR if it["collection"] == "담당자입력" else FILL_EVIDENCE)

    styles.set_widths(ws, widths)
    ws.freeze_panes = "C2"
    ws.row_dimensions[1].height = 30

    _guide(wb, items, date)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"2. 현황마스터_생성본_{date}.xlsx"
    wb.save(str(out))
    n_op = sum(1 for it in items if it["collection"] == "담당자입력")
    print(f"발행: {out.relative_to(config.ROOT.parent)}")
    print(f"  현황 항목 {len(items)}개 (담당자입력 {n_op} · 증빙확인 {len(items)-n_op})")
    print(f"  규정 매핑 컬럼(동적): {reg_names}")


if __name__ == "__main__":
    main()
