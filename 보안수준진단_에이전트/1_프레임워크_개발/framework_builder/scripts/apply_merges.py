"""검토된 병합 후보 적용 — 승인된 행만 controls.yaml에 반영한다.

흐름: build/2_병합검토표.xlsx → controls.yaml 재생성 → 체크리스트.xlsx
- 승인된 그룹만 병합(merge._merge_group: 근거 합치기·위험도 최댓값 — 결정적 처리).
- 통합 항목 제목은 검토표의 '통합 제안 제목'을 사용(사람이 수정했으면 그 값).
- 추적성: 통합 항목에 merged_from(원래 id·제목)을 남긴다. 근거(basis)는 보존되므로
  이후 scripts/build_rubrics.py로 루브릭을 재생성하면 합쳐진 모든 의무를 커버한다.

승인 판단:
- 기본: 사람이 '결정' 열에 '승인'을 입력한 행만.
- --auto-safe: 위에 더해 검토자 AI가 '자동안전'으로 분류한 행(승인추천+손실'하')도 자동 승인.
  (사람확인·거부추천은 절대 자동 적용 안 함 — 보류/분리 유지)

사용: python3 scripts/apply_merges.py            # 사람 '승인'만
      python3 scripts/apply_merges.py --auto-safe  # AI 자동안전 + 사람 '승인'
"""
from __future__ import annotations

import datetime
import sys
from pathlib import Path

import yaml
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import checklist, config, merge, publish  # noqa: E402

CONTROLS = config.ROOT / "data" / "controls.yaml"
REVIEW = config.ROOT / "build" / "2_병합검토표.xlsx"


def _col_index(ws, *keywords: str) -> int:
    """헤더 행(1행)에서 keyword를 포함하는 첫 열의 0-based 인덱스. 레이아웃 변경에 견딤."""
    headers = [str(c.value or "") for c in ws[1]]
    for i, h in enumerate(headers):
        if all(k in h for k in keywords):
            return i
    raise SystemExit(f"[검토표 형식 오류] 열을 찾지 못함: {keywords}\n  헤더: {headers}")


def _read_approved(auto_safe: bool = False) -> list[dict]:
    """승인된 행을 (members, title, src)로 반환. 열은 헤더명으로 찾는다.

    auto_safe=True면 '분류'가 '자동안전'인 행도 포함(검토자 AI가 안전판정).
    """
    wb = load_workbook(str(REVIEW))
    ws = wb.active
    i_decision = _col_index(ws, "결정")
    i_title = _col_index(ws, "통합 제안 제목")
    i_members = _col_index(ws, "멤버ID")
    i_tier = None
    if auto_safe:
        try:
            i_tier = _col_index(ws, "분류")
        except SystemExit:
            print("  ⚠ '분류' 열이 없어 --auto-safe 무시(검토 미실행?). 사람 '승인'만 적용.")
    approved = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        decision = (str(row[i_decision]).strip() if row[i_decision] else "")
        tier = (str(row[i_tier]).strip() if i_tier is not None and row[i_tier] else "")
        members_raw = row[i_members]
        if not members_raw:
            continue
        is_human = decision == "승인"
        is_auto = auto_safe and tier == "자동안전"
        if not (is_human or is_auto):
            continue
        members = [m.strip() for m in str(members_raw).split(",") if m.strip()]
        if len(members) >= 2:
            approved.append({"members": members, "title": str(row[i_title] or "").strip(),
                             "src": "사람" if is_human else "AI자동안전"})
    return approved


def main() -> None:
    config.require_openai()
    auto_safe = "--auto-safe" in sys.argv
    if not REVIEW.exists():
        raise SystemExit(f"[없음] 검토표가 없습니다: {REVIEW}\n  → 먼저 python3 scripts/propose_merges.py")

    controls = yaml.safe_load(CONTROLS.read_text(encoding="utf-8"))
    byid = {c["id"]: c for c in controls}
    approved = _read_approved(auto_safe)
    n_auto = sum(1 for g in approved if g["src"] == "AI자동안전")
    n_human = len(approved) - n_auto
    mode = "AI자동안전+사람승인" if auto_safe else "사람승인만"
    print(f"대상 통제 {len(controls)}개 · 승인된 병합 {len(approved)}건 "
          f"(모드: {mode} — AI자동 {n_auto} · 사람 {n_human})")
    if not approved:
        raise SystemExit("적용할 승인 건이 없습니다. ('결정'=승인 입력 또는 --auto-safe 사용)")

    # 원본 백업(되돌리기 안전장치)
    backup = CONTROLS.parent / "backup"
    backup.mkdir(exist_ok=True)
    (backup / "controls_before_merge_2026-06-09.yaml").write_text(
        CONTROLS.read_text(encoding="utf-8"), encoding="utf-8")

    used: set[str] = set()
    merged_items: list[dict] = []
    for grp in approved:
        members = [i for i in grp["members"] if i in byid and i not in used]
        if len(members) < 2:
            print(f"  ⚠ 건너뜀(멤버 부족/중복): {grp['members']}")
            continue
        used.update(members)
        item = merge._merge_group([byid[i] for i in members])
        if grp["title"]:
            item["title"] = grp["title"]
        item["merged_from"] = [f"{i}: {byid[i]['title']}" for i in members]
        merged_items.append(item)

    # 병합 안 된 통제는 그대로 유지
    kept = [c for c in controls if c["id"] not in used]
    result = [{k: v for k, v in c.items() if k != "id"} for c in kept] + merged_items

    # ID 재부여(영역별 일련번호)
    areas = yaml.safe_load((config.ROOT / "data" / "areas.yaml").read_text(encoding="utf-8"))
    codemap = {a["name"]: a["code"] for a in areas}
    counters: dict[str, int] = {}
    for c in result:
        code = codemap.get(c["area"], "ET")
        counters[code] = counters.get(code, 0) + 1
        c["id"] = f"{code}-{counters[code]:02d}"
    result.sort(key=lambda c: c["id"])
    ordered = [{"id": c.pop("id"), **c} for c in result]

    CONTROLS.write_text(
        yaml.safe_dump(ordered, allow_unicode=True, sort_keys=False, width=100),
        encoding="utf-8",
    )
    print(f"\n{len(controls)} → {len(ordered)}개  저장: {CONTROLS.name}")
    checklist.build(config.ROOT / "data", config.ROOT / "build")

    # 산출물 발행(표지 + 준거기준 메타)
    gen_date = datetime.date.today().isoformat()
    n_merged = len(merged_items)
    note = (f"병합: 검토자 AI 자동안전 {n_auto}건·사람승인 {n_human}건 반영(총 통합 {n_merged}건). "
            f"루브릭: 기본형(컨설턴트 재설계 build_rubrics 미적용).")
    out = publish.publish(n_controls=len(ordered), gen_date=gen_date, note=note)
    print(f"  → 산출물 발행: {out.relative_to(config.ROOT.parent)}")
    print("\n권장: 통합 항목의 루브릭·점검질문이 합쳐진 모든 의무를 담도록 "
          "python3 scripts/build_rubrics.py 로 루브릭 재생성")


if __name__ == "__main__":
    main()
