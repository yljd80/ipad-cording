"""[B] 진단 통합 드라이버 — 회사 증빙 → 현황 채움 → 채점.

회사를 진단할 때마다 실행하는 '진단 구간'. 아래 단계를 순서대로 실행:
  1) fill_master.py   제출 증빙 → 증빙확인 항목 AI 자동채움 (현황_자동채움_결과.yaml)
  2) run_scoring.py   통제↔현황 매핑 → 채점(루브릭) → 점수엔진 집계 → 4단계 발행

전제: [A] 빌드가 끝나 controls.yaml·master_items.yaml이 있어야 함.
각 단계는 개별로도 수동 실행 가능. 이 드라이버는 순서 자동화일 뿐.
(증빙 제출·담당자입력·근거불충분 보완은 사람 몫 — 자동화하지 않음)

사용:
  python3 scripts/run_diagnosis.py <증빙파일|폴더>                  # 전체 도메인
  python3 scripts/run_diagnosis.py <증빙> --domain "정보보호 거버넌스·조직"  # 도메인 한정
  python3 scripts/run_diagnosis.py --dry-run <증빙>                # 실행 계획만
기본 증빙 경로(생략 시): 3_보안정책_현행화/회사보안정책_원본 (fill_master 기본값)
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent


def _arg(args, flag):
    return args[args.index(flag) + 1] if flag in args else None


def main() -> None:
    args = sys.argv[1:]
    dry = "--dry-run" in args
    domain = _arg(args, "--domain")
    # 위치 인자(증빙 경로): 플래그·플래그값·--dry-run 제외한 첫 토큰
    skip = {"--domain", "--dry-run", domain}
    pos = [a for a in args if a not in skip and not a.startswith("--")]
    evidence = pos[0] if pos else None

    fill_args = ([evidence] if evidence else []) + (["--domain", domain] if domain else [])
    score_args = (["--domain", domain] if domain else [])
    steps = [("fill_master.py", fill_args), ("run_scoring.py", score_args)]

    print("=" * 60)
    print("[B] 진단 구간 — 회사 증빙 → 현황 채움 → 채점")
    print("=" * 60)
    if not evidence:
        print("· 증빙 경로 미지정 → fill_master 기본 폴더(3단계 회사보안정책_원본) 사용")
    for i, (script, extra) in enumerate(steps, 1):
        cmd = [sys.executable, str(SCRIPTS / script), *extra]
        print(f"\n── 단계 {i}/{len(steps)}: {script} {' '.join(extra)} ──")
        if dry:
            print("   (dry-run) " + " ".join(cmd))
            continue
        subprocess.run(cmd, check=True)
    print("\n[B] 진단 완료." if not dry else "\n[B] (dry-run) 계획만 출력함.")


if __name__ == "__main__":
    main()
