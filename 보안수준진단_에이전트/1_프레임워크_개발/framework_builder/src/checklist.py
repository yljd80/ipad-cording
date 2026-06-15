"""① 진단 체크리스트 생성기 — controls.yaml → .xlsx.

이번 단계는 데이터·서식만. 점수 자동 합산/등급 수식은 다음 단계(P3 점수엔진).
'평가점수'·'평가 사유'는 사용자가 채울 빈 칸으로 둔다.
"""
from __future__ import annotations

from pathlib import Path

import yaml
from openpyxl import Workbook

from . import scoring, styles


def _basis(c: dict) -> str:
    return "; ".join(f"{b.get('source', '')} {b['ref']}".strip() for b in c.get("basis", []))


# (헤더, controls 한 건에서 값 뽑는 함수, 열너비)
COLUMNS: list[tuple[str, object, float]] = [
    ("ID", lambda c: c["id"], 9),
    ("영역", lambda c: c["area"], 16),
    ("점검항목", lambda c: c["title"], 22),
    ("점검사항(평가 질문)", lambda c: c["checkpoint"], 42),
    ("근거", _basis, 26),
    ("위험도", lambda c: c["risk"], 7),
    ("가중치", lambda c: scoring.WEIGHTS.get(c["risk"], 1), 7),
    ("1점 기준", lambda c: c["rubric"]["1"], 22),
    ("2점 기준", lambda c: c["rubric"]["2"], 22),
    ("3점 기준", lambda c: c["rubric"]["3"], 22),
    ("4점 기준", lambda c: c["rubric"]["4"], 22),
    ("5점 기준", lambda c: c["rubric"]["5"], 22),
    ("평가점수(1~5)", lambda c: c.get("_score", ""), 12),   # 채점 시 채워짐(빌드 땐 빈칸)
    ("평가 사유", lambda c: c.get("_reason", ""), 24),       # 채점 시 채워짐
    ("증빙 예시", lambda c: c.get("evidence", ""), 24),
]


def generate(controls: list[dict], out_path: str | Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "진단체크리스트"

    for j, (name, _, _) in enumerate(COLUMNS, start=1):       # 헤더
        styles.style_header_cell(ws.cell(row=1, column=j, value=name))

    for i, c in enumerate(controls, start=2):                 # 데이터
        for j, (_, getter, _) in enumerate(COLUMNS, start=1):
            cell = ws.cell(row=i, column=j, value=getter(c))
            cell.alignment = styles.WRAP
            cell.border = styles.BORDER

    styles.set_widths(ws, [w for _, _, w in COLUMNS])
    ws.freeze_panes = "A2"        # 헤더 고정
    ws.row_dimensions[1].height = 24

    scoring.add_summary(wb, ws, controls, COLUMNS)   # 영역별 집계 시트(점수 수식)

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(out_path))


def build(data_dir: str | Path, output_dir: str | Path) -> Path:
    """build.py 등록용 — controls.yaml을 읽어 체크리스트.xlsx 생성."""
    controls = yaml.safe_load((Path(data_dir) / "controls.yaml").read_text(encoding="utf-8"))
    out = Path(output_dir) / "1_진단체크리스트.xlsx"
    generate(controls, out)
    print(f"  → {out.name} ({len(controls)}개 점검사항)")
    return out
