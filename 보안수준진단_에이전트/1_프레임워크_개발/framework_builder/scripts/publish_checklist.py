"""체크리스트 발행만 단독 실행 — 병합·재추출 없이 현재 산출물을 산출물 폴더로 발행.

build/1_진단체크리스트.xlsx 가 없으면 controls.yaml 로 먼저 생성한 뒤 발행한다.
표지(생성일·통제수·적용 준거기준)를 붙여 1_프레임워크_개발/산출물/ 에 저장.

사용: python3 scripts/publish_checklist.py
"""
from __future__ import annotations

import datetime
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import checklist, config, publish  # noqa: E402

CONTROLS = config.ROOT / "data" / "controls.yaml"


def main() -> None:
    controls = yaml.safe_load(CONTROLS.read_text(encoding="utf-8"))
    n = len(controls)

    # 체크리스트가 없으면 먼저 생성
    if not publish.BUILD_CHECKLIST.exists():
        print("체크리스트가 없어 controls.yaml 로 생성합니다…")
        checklist.build(config.ROOT / "data", config.ROOT / "build")

    gen_date = datetime.date.today().isoformat()
    note = f"발행 전용 실행. 통제 {n}개. (병합·재추출 없음)"
    out = publish.publish(n_controls=n, gen_date=gen_date, note=note)
    print(f"산출물 발행: {out.relative_to(config.ROOT.parent)} ({n}개 점검항목)")


if __name__ == "__main__":
    main()
