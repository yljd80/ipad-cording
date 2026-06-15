"""최종 산출물 발행 — 생성된 진단 체크리스트에 '표지'(준거기준·메타)를 붙여 산출물 폴더로 발행.

CLAUDE.md 규칙: 산출물에는 사용한 준거 기준의 ID·버전·기준일을 함께 기록한다.
준거기준은 단일 출처(규정_참고자료/준거기준_목록.md)에서 상태='적용'만 읽는다(버전 미확인은 그대로 표기).
"""
from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook

from . import config, styles

# framework_builder 의 상위(1_프레임워크_개발) 기준
STAGE_ROOT = config.ROOT.parent
REGS_MD = STAGE_ROOT / "규정_참고자료" / "준거기준_목록.md"
OUT_DIR = STAGE_ROOT / "산출물"
BUILD_CHECKLIST = config.ROOT / "build" / "1_진단체크리스트.xlsx"


def _read_applied_standards() -> list[dict]:
    """준거기준_목록.md의 표에서 상태='적용'인 기준만 파싱."""
    if not REGS_MD.exists():
        return []
    out = []
    for line in REGS_MD.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line.startswith("| STD-"):
            continue
        cols = [c.strip() for c in line.strip("|").split("|")]
        if len(cols) < 6:
            continue
        std_id, name, target, version, date, status = cols[:6]
        if status != "적용":
            continue
        out.append({"id": std_id, "name": name, "target": target,
                    "version": version, "date": date})
    return out


def _add_cover(wb, *, n_controls: int, gen_date: str, note: str) -> None:
    """워크북 맨 앞에 표지 시트 추가."""
    ws = wb.create_sheet("표지", 0)
    ws.column_dimensions["A"].width = 18
    ws.column_dimensions["B"].width = 80

    def kv(r, k, v):
        a = ws.cell(row=r, column=1, value=k)
        a.font = styles.HEADER_FONT
        a.fill = styles.HEADER_FILL
        a.alignment = styles.CENTER
        a.border = styles.BORDER
        b = ws.cell(row=r, column=2, value=v)
        b.alignment = styles.WRAP
        b.border = styles.BORDER

    ws.cell(row=1, column=1, value="보안진단 체크리스트 — 산출물 표지").font = \
        styles.Font(bold=True, size=13)
    kv(3, "산출물명", "보안진단 체크리스트")
    kv(4, "생성일자", gen_date)
    kv(5, "점검항목 수", f"{n_controls}개")
    kv(6, "산출 도구", "framework_builder (규정 비종속 추출·병합 파이프라인)")
    kv(7, "비고", note)

    # 준거기준 표
    r0 = 9
    ws.cell(row=r0, column=1, value="적용 준거기준 (상태='적용')").font = styles.Font(bold=True)
    headers = ["ID", "기준명", "적용대상", "버전/개정", "기준일"]
    widths = [10, 50, 9, 16, 14]
    hr = r0 + 1
    for j, (h, w) in enumerate(zip(headers, widths), start=1):
        styles.style_header_cell(ws.cell(row=hr, column=j, value=h))
        ws.column_dimensions[chr(64 + j)].width = max(ws.column_dimensions[chr(64 + j)].width or 0, w)
    stds = _read_applied_standards()
    for i, s in enumerate(stds, start=hr + 1):
        for j, key in enumerate(["id", "name", "target", "version", "date"], start=1):
            val = s[key]
            if key in ("version", "date") and "확인" in val:
                val = "미확인"
            cell = ws.cell(row=i, column=j, value=val)
            cell.alignment = styles.WRAP
            cell.border = styles.BORDER
    if not stds:
        ws.cell(row=hr + 1, column=1, value="(준거기준_목록.md에서 '적용' 기준을 찾지 못함)")


def publish(*, n_controls: int, gen_date: str, note: str = "") -> Path:
    """build/1_진단체크리스트.xlsx에 표지를 붙여 산출물 폴더로 발행. 발행 경로 반환."""
    if not BUILD_CHECKLIST.exists():
        raise FileNotFoundError(f"체크리스트가 없습니다: {BUILD_CHECKLIST} (먼저 체크리스트 생성)")
    wb = load_workbook(str(BUILD_CHECKLIST))
    _add_cover(wb, n_controls=n_controls, gen_date=gen_date, note=note)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"1. 보안진단 체크리스트_생성본_{gen_date}.xlsx"
    wb.save(str(out))
    return out
