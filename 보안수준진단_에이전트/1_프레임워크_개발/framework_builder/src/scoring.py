"""점수엔진 — 가중치·영역별 가중평균·등급을 엑셀 수식으로 넣는다.

규칙(확정):
  - 가중치: 위험도 상/중/하 = 3/2/1
  - 종합/영역 점수: 가중평균(5점 만점)
  - 등급(5점): 우수 4.5+ / 양호 3.5+ / 보통 2.5+ / 미흡 1.5+ / 취약 1.5미만
  - N/A: '해당없음(N/A)'은 분모 제외, '미점검(빈칸)'은 완료율로 경고
수식은 셀에 직접 넣어, 사용자가 평가점수를 입력하면 자동 계산된다.
"""
from __future__ import annotations

from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from . import styles

WEIGHTS = {"상": 3, "중": 2, "하": 1}


def _grade(avg_ref: str) -> str:
    """5점 평균 셀(avg_ref) → 등급 수식."""
    return (
        f'=IF(NOT(ISNUMBER({avg_ref})),"-",'
        f'IF({avg_ref}>=4.5,"우수",IF({avg_ref}>=3.5,"양호",'
        f'IF({avg_ref}>=2.5,"보통",IF({avg_ref}>=1.5,"미흡","취약")))))'
    )


def _col_letter(columns: list, header: str) -> str:
    for i, (name, _, _) in enumerate(columns, start=1):
        if name.startswith(header):
            return get_column_letter(i)
    raise KeyError(header)


def add_summary(wb, checklist_ws, controls: list[dict], columns: list) -> None:
    """체크리스트를 참조하는 '영역별 집계' 시트를 맨 앞에 추가한다."""
    sheet = checklist_ws.title
    last = len(controls) + 1                       # 데이터 마지막 행
    b = _col_letter(columns, "영역")
    g = _col_letter(columns, "가중치")
    m = _col_letter(columns, "평가점수")
    area_r = f"'{sheet}'!${b}$2:${b}${last}"
    w_r = f"'{sheet}'!${g}$2:${g}${last}"
    s_r = f"'{sheet}'!${m}$2:${m}${last}"

    ws = wb.create_sheet("영역별 집계", index=0)
    headers = ["영역", "평가대상", "평가완료", "미점검", "완료율", "가중평균(5점)", "등급"]
    for j, h in enumerate(headers, start=1):
        styles.style_header_cell(ws.cell(row=1, column=j, value=h))

    areas: list[str] = []
    for c in controls:
        if c["area"] not in areas:
            areas.append(c["area"])

    def write_row(row: int, label: str, area_filter: str | None) -> None:
        ws.cell(row=row, column=1, value=label)
        if area_filter is not None:                # 영역 행
            a = area_filter
            ws.cell(row=row, column=2,
                    value=f'=COUNTIF({area_r},"{a}")-COUNTIFS({area_r},"{a}",{s_r},"N/A")')
            ws.cell(row=row, column=3,
                    value=f'=SUMPRODUCT(({area_r}="{a}")*ISNUMBER({s_r}))')
            ws.cell(row=row, column=6,
                    value=f'=IFERROR(SUMPRODUCT(({area_r}="{a}")*IF(ISNUMBER({s_r}),{s_r},0)*{w_r})'
                          f'/SUMPRODUCT(({area_r}="{a}")*ISNUMBER({s_r})*{w_r}),"-")')
        else:                                      # 종합 행
            ws.cell(row=row, column=2, value=f'=({last}-1)-COUNTIF({s_r},"N/A")')
            ws.cell(row=row, column=3, value=f'=SUMPRODUCT(ISNUMBER({s_r})*1)')
            ws.cell(row=row, column=6,
                    value=f'=IFERROR(SUMPRODUCT(IF(ISNUMBER({s_r}),{s_r},0)*{w_r})'
                          f'/SUMPRODUCT(ISNUMBER({s_r})*{w_r}),"-")')
        ws.cell(row=row, column=4, value=f"=B{row}-C{row}")
        ws.cell(row=row, column=5, value=f'=IFERROR(C{row}/B{row},"-")')
        ws.cell(row=row, column=7, value=_grade(f"F{row}"))

    r = 2
    for area in areas:
        write_row(r, area, area)
        r += 1
    write_row(r, "종합", None)
    ws.cell(row=r, column=1).font = Font(bold=True)

    styles.set_widths(ws, [22, 9, 9, 8, 8, 13, 7])
    ws.cell(row=r + 2, column=1,
            value="※ 평가점수 입력법: 1~5 점수 / 해당없음=N/A / 미점검=빈칸(완료율에 반영)")
