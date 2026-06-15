"""[A] 빌드 통합 드라이버 — 규정 → 체크리스트 + 현황 마스터 양식.

규정이 바뀔 때만(예: 월 1회) 실행하는 '빌드 구간'. 아래 단계를 순서대로 실행:
  1) run_pipeline.py      추출→병합→루브릭→체크리스트→발행 (controls.yaml)
  2) build_master_items.py  공통 현황 항목 추출 (master_items.yaml)
  3) build_master_form.py   현황 마스터 양식 발행 (산출물)

각 단계는 개별로도 수동 실행 가능. 이 드라이버는 순서 자동화일 뿐.

사용:
  python3 scripts/build_all.py                 # 전체 빌드(추출부터)
  python3 scripts/build_all.py --skip-rubric   # 루브릭 생략(빠른 커버리지 확인)
  python3 scripts/build_all.py --skip-extract  # 추출 생략(기존 controls.yaml 재사용, 항목/양식만)
  python3 scripts/build_all.py --dry-run       # 실행 계획만 출력(호출 없음)
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent


def main() -> None:
    args = sys.argv[1:]
    dry = "--dry-run" in args
    skip_extract = "--skip-extract" in args
    skip_rubric = "--skip-rubric" in args

    steps: list[tuple[str, list[str]]] = []
    if not skip_extract:
        steps.append(("run_pipeline.py", ["--skip-rubric"] if skip_rubric else []))
    else:
        print("· 추출 생략(--skip-extract): 기존 controls.yaml 재사용")
    steps.append(("build_master_items.py", []))
    steps.append(("build_master_form.py", []))

    print("=" * 60)
    print("[A] 빌드 구간 — 규정 → 체크리스트 + 현황 양식")
    print("=" * 60)
    for i, (script, extra) in enumerate(steps, 1):
        cmd = [sys.executable, str(SCRIPTS / script), *extra]
        print(f"\n── 단계 {i}/{len(steps)}: {script} {' '.join(extra)} ──")
        if dry:
            print("   (dry-run) " + " ".join(cmd))
            continue
        subprocess.run(cmd, check=True)

    if not dry:
        # 빌드 산출물(체크리스트·현황양식)을 날짜별 버전 폴더로 보관
        import datetime
        import shutil
        out_dir = SCRIPTS.parent.parent / "산출물"
        vdir = out_dir / "버전" / datetime.date.today().isoformat()
        vdir.mkdir(parents=True, exist_ok=True)
        n = 0
        for f in out_dir.glob("*생성본*.xlsx"):
            shutil.copy(str(f), str(vdir / f.name))
            n += 1
        print(f"\n· 버전 보관: 산출물/버전/{datetime.date.today().isoformat()}/ ({n}개)")
    print("\n[A] 빌드 완료." if not dry else "\n[A] (dry-run) 계획만 출력함.")


if __name__ == "__main__":
    main()
