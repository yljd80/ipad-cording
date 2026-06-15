"""현황 마스터 개선 ③ — 증빙 자동채움 파이프라인.

제출 증빙을 읽어 공통 현황 항목(master_items.yaml)의 '증빙확인' 항목을 AI가 채운다.
- 담당자입력 항목: 자동채움 대상 아님(사람 직접 기술).
- 증빙확인 항목: fill.fill_fact로 충족 여부·근거 판정. 환각방지(근거 없으면 '근거불충분'→담당자).
규정 비종속(항목 텍스트·증빙만 사용). src/fill.py 재사용.

사용:
  python3 scripts/fill_master.py                          # 기본: 3단계 회사보안정책_원본 폴더
  python3 scripts/fill_master.py <증빙파일|폴더>            # 증빙 경로 지정
  python3 scripts/fill_master.py build/pilot_증빙_가상회사.md --domain "정보보호 거버넌스·조직"  # 시연
기본 증빙 폴더: ../../3_보안정책_현행화/회사보안정책_원본 (없거나 비면 경로 인자로 지정)
"""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml
from openpyxl import Workbook
from openpyxl.styles import PatternFill

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import config, docloader, fill, styles  # noqa: E402

ITEMS = config.ROOT / "data" / "master_items.yaml"
# 운영 기본 증빙 폴더: 3단계 회사 보안정책 원본 (없거나 비면 인자로 경로 지정)
DEFAULT_EVID = config.ROOT.parent.parent / "3_보안정책_현행화" / "회사보안정책_원본"
DEMO_EVID = config.ROOT / "build" / "pilot_증빙_가상회사.md"   # 시연용 가상 증빙
OUT = config.ROOT / "build" / "현황_자동채움_결과.xlsx"

STATUS_FILL = {
    "충족": PatternFill("solid", fgColor="E2EFDA"),
    "부분충족": PatternFill("solid", fgColor="FFF2CC"),
    "미충족": PatternFill("solid", fgColor="FCE4D6"),
    "근거불충분": PatternFill("solid", fgColor="D9D9D9"),
    "담당자 직접입력": PatternFill("solid", fgColor="DDEBF7"),
}


def _arg(flag, default=None):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default


def main() -> None:
    config.require_openai()
    domain = _arg("--domain")
    limit = int(_arg("--limit", "0") or 0)
    pos = [a for a in sys.argv[1:] if not a.startswith("--")
           and a != domain and a != _arg("--limit")]
    evid_path = Path(pos[0]) if pos else DEFAULT_EVID
    if not evid_path.is_absolute():
        evid_path = config.ROOT / evid_path

    items = yaml.safe_load(ITEMS.read_text(encoding="utf-8"))
    if domain:
        items = [it for it in items if it["domain"] == domain]
    if limit:
        items = items[:limit]
    evid_text = docloader.load_evidence(evid_path)

    targets = [it for it in items if it["collection"] == "증빙확인"]
    operator = [it for it in items if it["collection"] == "담당자입력"]
    print(f"증빙 자동채움: 증빙확인 {len(targets)}건 (담당자입력 {len(operator)}건 제외) "
          f"· 증빙 {evid_path.name}\n")

    def work(it):
        r = fill.fill_fact({"fact": it["item"], "evidence": it["evidence"]}, evid_text)
        return it, r

    results = []
    with ThreadPoolExecutor(max_workers=5) as ex:
        for it, r in ex.map(work, targets):
            results.append((it, r))
            print(f"  [{r['status']}] {it['id']} · {it['item'][:44]}")

    # 출력 xlsx
    wb = Workbook()
    ws = wb.active
    ws.title = "현황_자동채움"
    cols = [("항목ID", 9), ("도메인", 15), ("현황 항목", 44), ("수집방식", 9), ("판정", 11),
            ("현황(AI 도출)", 46), ("증빙 인용·출처", 38), ("신뢰도", 7), ("적용 통제", 24)]
    for j, (h, _) in enumerate(cols, start=1):
        styles.style_header_cell(ws.cell(row=1, column=j, value=h))
    r = 2
    for it, res in results:
        row = [it["id"], it["domain"], it["item"], it["collection"], res["status"],
               res["finding"], res["citation"], res["confidence"], ", ".join(it["controls"])]
        for j, v in enumerate(row, start=1):
            c = ws.cell(row=r, column=j, value=v)
            c.alignment = styles.WRAP
            c.border = styles.BORDER
        ws.cell(row=r, column=5).fill = STATUS_FILL.get(res["status"], PatternFill())
        r += 1
    for it in operator:   # 담당자입력은 채움 대상 아님 — 안내만
        row = [it["id"], it["domain"], it["item"], it["collection"], "담당자 직접입력",
               "", "", "", ", ".join(it["controls"])]
        for j, v in enumerate(row, start=1):
            c = ws.cell(row=r, column=j, value=v)
            c.alignment = styles.WRAP
            c.border = styles.BORDER
        ws.cell(row=r, column=5).fill = STATUS_FILL["담당자 직접입력"]
        r += 1
    styles.set_widths(ws, [w for _, w in cols])
    ws.freeze_panes = "A2"
    wb.save(str(OUT))

    # 채점(④)이 읽을 구조화 결과 yaml
    filled = [{"id": it["id"], "domain": it["domain"], "item": it["item"],
               "collection": "증빙확인", "status": res["status"],
               "finding": res["finding"], "citation": res["citation"],
               "controls": it["controls"]} for it, res in results]
    filled += [{"id": it["id"], "domain": it["domain"], "item": it["item"],
                "collection": "담당자입력", "status": "담당자입력(미작성)",
                "finding": "", "citation": "", "controls": it["controls"]} for it in operator]
    OUT.with_suffix(".yaml").write_text(
        yaml.safe_dump(filled, allow_unicode=True, sort_keys=False, width=100), encoding="utf-8")

    by = {}
    for _, res in results:
        by[res["status"]] = by.get(res["status"], 0) + 1
    auto = sum(v for k, v in by.items() if k != "근거불충분")
    print(f"\n저장: {OUT.relative_to(config.ROOT)}")
    print(f"  판정: " + " · ".join(f"{k} {v}" for k, v in by.items()))
    print(f"  자동채움 성공(근거 있음): {auto}/{len(results)} · "
          f"담당자 확인 필요: 근거불충분 {by.get('근거불충분', 0)} + 담당자입력 {len(operator)}")


if __name__ == "__main__":
    main()
