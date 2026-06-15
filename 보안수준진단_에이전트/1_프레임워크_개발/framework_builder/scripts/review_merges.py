"""병합 후보 적대적 '독립 검토' — 제안표를 검토자 모델로 심사해 사람 검토량을 줄인다.

흐름: build/2_병합검토표.xlsx(제안) → (검토자 모델 적대적 심사) → 같은 파일을 보강해 재작성
  - 각 후보에 AI판정(승인추천/사람확인/거부추천)·손실위험·반박결과·판정근거 추가
  - 분류: '자동안전'(승인추천+손실'하') / '사람필수'(그 외) — 사람필수가 위로 정렬
  - 분류 셀 색칠(자동안전=연녹/사람필수=연적)로 한눈에 구분
검토자는 분류기일 뿐, 손실 있는 통합의 최종 승인은 사람이 한다(설계 판단).

사용: python3 scripts/review_merges.py   (제안자와 다른 모델 권장 — .env OPENAI_REVIEW_MODEL)
"""
from __future__ import annotations

import sys
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import config, review, styles  # noqa: E402

REVIEW = config.ROOT / "build" / "2_병합검토표.xlsx"

FILL_SAFE = PatternFill("solid", fgColor="E2EFDA")   # 연녹 — 자동안전
FILL_HUMAN = PatternFill("solid", fgColor="FCE4D6")  # 연적 — 사람필수

# (헤더, 후보 dict에서 값 뽑기, 너비)
COLUMNS = [
    ("후보ID", lambda c: c["id"], 8),
    ("분류", lambda c: c["tier"], 10),
    ("AI판정", lambda c: c["verdict"], 10),
    ("손실위험", lambda c: c["loss_risk"], 8),
    ("영역", lambda c: c["area"], 15),
    ("통제수", lambda c: len(c["members"]), 7),
    ("통합 제안 제목", lambda c: c["merged_title"], 24),
    ("포함 항목(현재)", lambda c: c["members_text"], 46),
    ("AI 반박결과", lambda c: c["refute"], 30),
    ("AI 판정근거", lambda c: c["review_reason"], 30),
    ("제안 근거", lambda c: c["reason"], 26),
    ("제안 주의", lambda c: c["caution"], 26),
    ("제안 신뢰도", lambda c: c["confidence"], 8),
    ("결정(승인/거부)", lambda c: c.get("decision", ""), 13),   # 사람이 채움
    ("비고", lambda c: c.get("note", ""), 16),                   # 사람이 채움
    ("멤버ID(자동·수정금지)", lambda c: ",".join(c["members"]), 16),
]


def _read_proposal() -> list[dict]:
    """제안표를 후보 dict 목록으로 읽는다(헤더명 기반 — 레이아웃 변경에 견딤)."""
    ws = load_workbook(str(REVIEW)).active
    headers = [str(c.value or "") for c in ws[1]]

    def idx(*kw):
        for i, h in enumerate(headers):
            if all(k in h for k in kw):
                return i
        raise SystemExit(f"[제안표 형식 오류] 열 못 찾음: {kw}")

    i = {k: idx(*v) for k, v in {
        "id": ("후보ID",), "area": ("영역",), "title": ("통합 제안 제목",),
        "members_text": ("포함 항목",), "reason": ("근거",), "caution": ("주의",),
        "confidence": ("신뢰도",), "members": ("멤버ID",),
    }.items()}
    has_decision = any("결정" in h for h in headers)
    i_dec = next((j for j, h in enumerate(headers) if "결정" in h), None)
    i_note = next((j for j, h in enumerate(headers) if "비고" in h), None)

    out = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row[i["id"]]:
            continue
        members = [m.strip() for m in str(row[i["members"]] or "").split(",") if m.strip()]
        out.append({
            "id": str(row[i["id"]]), "area": str(row[i["area"]]),
            "merged_title": str(row[i["title"]] or ""),
            "members_text": str(row[i["members_text"]] or ""),
            "reason": str(row[i["reason"]] or ""), "caution": str(row[i["caution"]] or ""),
            "confidence": str(row[i["confidence"]] or ""), "members": members,
            "decision": str(row[i_dec] or "") if has_decision and i_dec is not None else "",
            "note": str(row[i_note] or "") if i_note is not None else "",
        })
    return out


def main() -> None:
    config.require_openai()
    if not REVIEW.exists():
        raise SystemExit(f"[없음] 제안표가 없습니다: {REVIEW}\n  → 먼저 python3 scripts/propose_merges.py")

    cands = _read_proposal()
    print(f"검토 대상 후보 {len(cands)}건\n")
    reviewed = review.review_by_area(cands)

    # 정렬: 사람필수 먼저, 그 안에서 후보ID 순
    reviewed.sort(key=lambda c: (0 if c["tier"] == "사람필수" else 1, c["id"]))

    wb = Workbook()
    ws = wb.active
    ws.title = "병합검토표"
    for j, (name, _, _) in enumerate(COLUMNS, start=1):
        styles.style_header_cell(ws.cell(row=1, column=j, value=name))

    for r, c in enumerate(reviewed, start=2):
        for j, (_, getter, _) in enumerate(COLUMNS, start=1):
            cell = ws.cell(row=r, column=j, value=getter(c))
            cell.alignment = styles.WRAP
            cell.border = styles.BORDER
        ws.cell(row=r, column=2).fill = FILL_HUMAN if c["tier"] == "사람필수" else FILL_SAFE

    # 결정 열 드롭다운
    dec_col = next(j for j, (n, _, _) in enumerate(COLUMNS, start=1) if "결정" in n)
    mem_col = next(j for j, (n, _, _) in enumerate(COLUMNS, start=1) if "멤버ID" in n)
    dv = DataValidation(type="list", formula1='"승인,거부,보류"', allow_blank=True)
    ws.add_data_validation(dv)
    last = len(reviewed) + 1
    if last >= 2:
        dv.add(f"{get_column_letter(dec_col)}2:{get_column_letter(dec_col)}{last}")

    styles.set_widths(ws, [w for _, _, w in COLUMNS])
    ws.column_dimensions[get_column_letter(mem_col)].hidden = True
    ws.freeze_panes = "B2"
    ws.row_dimensions[1].height = 28
    wb.save(str(REVIEW))

    # 통계
    safe = [c for c in reviewed if c["tier"] == "자동안전"]
    human = [c for c in reviewed if c["tier"] == "사람필수"]
    vc = {"승인추천": 0, "사람확인": 0, "거부추천": 0}
    for c in reviewed:
        vc[c["verdict"]] = vc.get(c["verdict"], 0) + 1
    safe_red = sum(len(c["members"]) - 1 for c in safe)

    print(f"\n저장: {REVIEW.name}")
    print(f"  AI판정: 승인추천 {vc['승인추천']} · 사람확인 {vc['사람확인']} · 거부추천 {vc['거부추천']}")
    print(f"  분류: 자동안전 {len(safe)}건(-{safe_red}) · 사람필수 {len(human)}건")
    print(f"  → 사람이 직접 볼 건 {len(human)}건 (전체 {len(reviewed)}건에서 축소)")
    print("\n다음: '결정' 열 작성(자동안전은 스팟체크, 사람필수는 정독) → python3 scripts/apply_merges.py")


if __name__ == "__main__":
    main()
