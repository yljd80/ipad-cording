"""④ 채점 연계 — 채워진 현황 + 통제별 루브릭 → 1~5점 + 사유 → 보안진단 체크리스트 채움.

흐름: 통제별로 매핑된 현황을 모아 score.score_control로 채점 → **체크리스트 양식의 평가점수·사유 칸을
채워** 발행(점수엔진 집계 포함) → 4_보안진단/산출물/ + 날짜별 버전 보관.
환각 방지: 근거 불충분 통제는 '미평가'(빈칸 → 점수엔진 완료율 경고). 추측 점수 없음.

사용:
  python3 scripts/run_scoring.py                         # 채워진 현황 전체로 채점
  python3 scripts/run_scoring.py --domain "정보보호 거버넌스·조직"   # 도메인 한정(시연)
  python3 scripts/run_scoring.py --filled build/현황_자동채움_결과.yaml
"""
from __future__ import annotations

import datetime
import shutil
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import checklist, config, score  # noqa: E402

CONTROLS = config.ROOT / "data" / "controls.yaml"
DEFAULT_FILLED = config.ROOT / "build" / "현황_자동채움_결과.yaml"
OUT_DIR = config.ROOT.parent.parent / "4_보안진단" / "산출물"


def _arg(flag, default=None):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default


def main() -> None:
    config.require_openai()
    domain = _arg("--domain")
    filled_path = Path(_arg("--filled", str(DEFAULT_FILLED)))
    if not filled_path.is_absolute():
        filled_path = config.ROOT / filled_path
    if not filled_path.exists():
        raise SystemExit(f"[없음] 채워진 현황이 없습니다: {filled_path}\n  → 먼저 scripts/fill_master.py")

    controls = yaml.safe_load(CONTROLS.read_text(encoding="utf-8"))
    filled = yaml.safe_load(filled_path.read_text(encoding="utf-8"))

    # 통제 → 매핑된 현황(채워진 값)
    by_control: dict[str, list] = defaultdict(list)
    for f in filled:
        for cid in f.get("controls", []):
            by_control[cid].append(f)

    targets = [c for c in controls if (not domain or c["area"] == domain)]
    scorable = [c for c in targets if by_control.get(c["id"])]   # 현황 없는 통제는 자동 미평가
    print(f"채점 대상 {len(targets)}개" + (f" · 영역 '{domain}'" if domain else "")
          + f" (현황 있음 {len(scorable)} / 없음 {len(targets) - len(scorable)})\n")

    def fmt_evidence(c):
        lines = []
        for f in by_control.get(c["id"], []):
            cite = f.get("citation", "")
            lines.append(f"- [{f['item'][:40]}] 판정:{f.get('status', '')} | {f.get('finding', '')[:90]}"
                         + (f" (근거: {cite[:70]})" if cite else ""))
        return "\n".join(lines)

    def work(c):
        return c["id"], score.score_control(c, fmt_evidence(c))

    scored = {}
    with ThreadPoolExecutor(max_workers=5) as ex:
        for cid, r in ex.map(work, scorable):
            scored[cid] = r
            print(f"  [{r['score']}점] {cid}")

    # 체크리스트 양식의 평가점수·사유 칸에 채워 넣을 값(_score/_reason)
    for c in targets:
        r = scored.get(c["id"], {"score": "미평가", "reason": "관련 현황 미수집",
                                 "citation": "", "confidence": "하"})
        s = r["score"]
        c["_score"] = int(s) if s.isdigit() else ""      # 미평가=빈칸(완료율 경고)
        reason = ("[미평가] " if s == "미평가" else "") + r.get("reason", "")
        if r.get("citation"):
            reason += f"  ※근거: {r['citation']}"
        reason += f"  (신뢰도 {r.get('confidence', '-')})"
        c["_reason"] = reason
        c["_raw"] = s

    # 체크리스트 양식에 채워 발행 (+ 점수엔진 집계 시트)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    date = datetime.date.today().isoformat()
    out = OUT_DIR / f"보안진단 체크리스트_진단본_{date}.xlsx"
    checklist.generate(targets, out)

    # 날짜별 버전 보관
    vdir = OUT_DIR / "버전" / date
    vdir.mkdir(parents=True, exist_ok=True)
    shutil.copy(str(out), str(vdir / out.name))

    dist = defaultdict(int)
    for c in targets:
        dist[c["_raw"]] += 1
    print(f"\n발행: {out.relative_to(config.ROOT.parent.parent)}")
    print(f"  버전 보관: 4_보안진단/산출물/버전/{date}/")
    print("  점수 분포: " + " · ".join(f"{k}={dist[k]}" for k in ["5", "4", "3", "2", "1", "미평가"] if dist[k]))
    print(f"  미평가(근거 부족) {dist['미평가']}건 — 담당자 확인 필요")


if __name__ == "__main__":
    main()
