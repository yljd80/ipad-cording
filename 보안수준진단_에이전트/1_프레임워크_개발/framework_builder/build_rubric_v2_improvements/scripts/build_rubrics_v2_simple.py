#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_rubric_v2 간단 버전 — 규정 파일 없이 basis quote 기반 재설계
"""
import sys
import io
import datetime
from pathlib import Path

# Windows PowerShell UTF-8 지원
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src import config, rubric

CONTROLS_FILE = config.ROOT / "data" / "controls.yaml"
V2_OUTPUT = config.ROOT / "build_rubric_v2_improvements" / "data" / "controls_v2.yaml"


def main():
    import yaml

    print("=" * 70)
    print("build_rubric_v2 — 루브릭 재설계 (basis quote 기반)")
    print("=" * 70)

    # 1) 기존 controls.yaml 로드
    controls = yaml.safe_load(CONTROLS_FILE.read_text(encoding="utf-8"))
    print(f"\n[1] 기존 controls.yaml 로드: {len(controls)}개 통제")

    # 2) 전 루브릭 스냅샷 (변경 추적용)
    before = {c["id"]: dict(c.get("rubric", {})) for c in controls}

    # 3) rubric.build_all() 호출 — chunks_by_source는 빈 딕셔너리
    #    resolve_sources()는 빈 chunks_by_source일 때 basis의 quote만 사용
    print(f"\n[2] build_rubric_v2.md 프롬프트로 루브릭 재설계 중...")
    print(f"    모델: {config.OPENAI_MODEL}")
    print(f"    (예상 시간: 20-30분)")
    print()

    config.require_openai()
    rubric.build_all(controls, {}, workers=5)

    # 4) 결과 저장 (원본 보호: v2 폴더에만 저장)
    print(f"\n[3] 결과 저장...")

    # v2 전용 경로에만 저장 (원본 data/controls.yaml은 변경하지 않음)
    V2_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    V2_OUTPUT.write_text(
        yaml.safe_dump(controls, allow_unicode=True, sort_keys=False, width=100),
        encoding="utf-8"
    )
    print(f"    ✓ {V2_OUTPUT.relative_to(config.ROOT)}")
    print(f"    (원본 data/controls.yaml은 변경하지 않음)")

    # 5) 요약
    changed_count = sum(
        1 for c in controls for k in "12345"
        if before.get(c["id"], {}).get(k, "") != c.get("rubric", {}).get(k, "")
    )

    print("\n" + "=" * 70)
    print("✅ v2 루브릭 재설계 완료!")
    print("=" * 70)
    print(f"\n📊 결과:")
    print(f"  • 총 {len(controls)}개 통제 처리")
    print(f"  • 변경된 루브릭 레벨: {changed_count}개")
    print(f"\n📁 저장된 파일:")
    print(f"  • data/controls.yaml (원본 위치)")
    print(f"  • build_rubric_v2_improvements/data/controls_v2.yaml (v2 복사)")


if __name__ == "__main__":
    main()
