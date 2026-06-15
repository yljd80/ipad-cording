"""보안 수준 진단 프레임워크 빌더 — 엔트리포인트.

data/controls.yaml(단일 출처) → build/*.xlsx(진단 양식) 생성기를 단계별로 오케스트레이션한다.
P0 단계에서는 골격만 동작한다(등록된 생성기 없음).
"""
from __future__ import annotations

import argparse
from pathlib import Path

from src import checklist

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"        # 통제 데이터 단일 출처
OUTPUT_DIR = ROOT / "build"     # 개발용 출력 (확정본은 ../산출물/ 로 발행)

# 산출물 생성기 레지스트리 — 단계별로 채워진다.
BUILDERS = {
    "checklist": checklist.build,   # ① 진단 체크리스트 (P2)
    # "status": status.build,       # ② 현황마스터 (P5)
    # "gap":    gap.build,          # ③ 갭분석 (P5)
}


def main() -> None:
    parser = argparse.ArgumentParser(description="보안 수준 진단 프레임워크 빌더")
    parser.add_argument(
        "targets", nargs="*", default=["all"],
        help="생성할 산출물: checklist / status / gap / all (기본: all)",
    )
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(exist_ok=True)

    if not BUILDERS:
        print("[P0] 프로젝트 골격 준비 완료 — 아직 등록된 생성기가 없습니다.")
        print(f"     데이터 경로 : {DATA_DIR}")
        print(f"     출력 경로   : {OUTPUT_DIR}")
        return

    targets = list(BUILDERS) if "all" in args.targets else args.targets
    for name in targets:
        builder = BUILDERS.get(name)
        if builder is None:
            print(f"[건너뜀] 알 수 없는 산출물: {name}")
            continue
        print(f"[생성] {name} …")
        builder(DATA_DIR, OUTPUT_DIR)
    print("완료.")


if __name__ == "__main__":
    main()
