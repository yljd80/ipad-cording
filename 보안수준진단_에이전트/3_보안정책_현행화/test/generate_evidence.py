#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
증적자료 자동 생성 에이전트 (메인 진입점)

사용법:
    python generate_evidence.py --company "회사명" --type "회사유형" --employees 직원수 --date "YYYY-MM-DD"

예시:
    python generate_evidence.py --company "OO은행" --type "은행" --employees 3000 --date "2026-06-11"
"""

import argparse
import json
import sys
import logging
from pathlib import Path
from datetime import datetime
import shutil

# 기본 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# 현재 스크립트의 디렉토리를 Python path에 추가
script_dir = Path(__file__).parent
sys.path.insert(0, str(script_dir))

# .env 파일 로드
import os
try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = lambda x: None

env_file = Path(__file__).parent / '.env'
if env_file.exists():
    load_dotenv(str(env_file))
    print(f"[DEBUG] .env 파일 로드: {env_file}")
else:
    print(f"[DEBUG] .env 파일 없음: {env_file}")

from evidence_generator import EvidenceGenerator


def parse_arguments():
    """커맨드라인 파라미터 파싱"""
    parser = argparse.ArgumentParser(
        description="증적자료 자동 생성 에이전트",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
예시:
  python generate_evidence.py --company "OO은행" --type "은행" --employees 3000 --date "2026-06-11"
        """
    )

    parser.add_argument(
        '--company',
        type=str,
        required=True,
        help='회사명 (1-50자)'
    )

    parser.add_argument(
        '--type',
        type=str,
        required=True,
        choices=['은행', '금융기관', '공공기관', '해외기업'],
        help='회사 유형'
    )

    parser.add_argument(
        '--employees',
        type=int,
        required=True,
        help='직원 규모 (1-100000)'
    )

    parser.add_argument(
        '--date',
        type=str,
        required=True,
        help='기준 날짜 (YYYY-MM-DD 형식)'
    )

    return parser.parse_args()


def validate_parameters(args):
    """파라미터 검증"""
    errors = []

    # 회사명 검증
    if not args.company or len(args.company) > 50:
        errors.append("회사명은 1-50자 사이여야 합니다")

    # 직원 규모 검증
    if args.employees < 1 or args.employees > 100000:
        errors.append("직원 규모는 1-100,000 사이여야 합니다")

    # 날짜 검증
    try:
        datetime.strptime(args.date, '%Y-%m-%d')
    except ValueError:
        errors.append("날짜 형식이 올바르지 않습니다 (YYYY-MM-DD 형식 사용)")

    if errors:
        print("\n[ERROR] 파라미터 검증 실패")
        for error in errors:
            print(f"  - {error}")
        return False

    return True


def load_evidence_list(json_path):
    """증적자료 목록 로드"""
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        items = data.get('items', [])
        if not items:
            print("[ERROR] 증적자료 항목이 없습니다")
            return None
        return items
    except FileNotFoundError:
        print(f"[ERROR] 파일을 찾을 수 없습니다: {json_path}")
        return None
    except json.JSONDecodeError:
        print(f"[ERROR] JSON 파일 형식이 올바르지 않습니다: {json_path}")
        return None


def cleanup_output_directory(output_dir):
    """기존 증적자료 폴더 초기화 (파일 잠금 무시)"""
    if output_dir.exists():
        try:
            shutil.rmtree(output_dir)
        except (PermissionError, OSError):
            # 파일이 잠겨있으면 개별 파일만 삭제
            for file_path in output_dir.glob('*'):
                try:
                    if file_path.is_file():
                        file_path.unlink()
                    elif file_path.is_dir():
                        shutil.rmtree(file_path, ignore_errors=True)
                except (PermissionError, OSError):
                    pass
    output_dir.mkdir(parents=True, exist_ok=True)


def main():
    """메인 실행 함수"""
    # 시작
    print("\n" + "="*60)
    print("증적자료 자동 생성 에이전트")
    print("="*60 + "\n")

    # 파라미터 파싱
    args = parse_arguments()

    # 파라미터 검증
    if not validate_parameters(args):
        return 1

    # 경로 설정
    test_dir = Path(__file__).parent
    parent_dir = test_dir.parent
    json_file = test_dir / 'evidence_list.json'
    output_dir = parent_dir / '회사보안정책_원본'

    # 증적자료 목록 로드
    print(f"[INFO] 증적자료 목록 로드 중...")
    items = load_evidence_list(json_file)
    if items is None:
        return 1
    print(f"[OK] {len(items)}개 항목 로드 완료\n")

    # 출력 디렉토리 초기화
    print(f"[INFO] 기존 파일 정리 중...")
    cleanup_output_directory(output_dir)
    print(f"[OK] 새 폴더 생성 완료: {output_dir}\n")

    # 에이전트 초기화 및 실행
    try:
        print(f"[INFO] 에이전트 초기화 중...")
        print(f"  - 회사명: {args.company}")
        print(f"  - 회사유형: {args.type}")
        print(f"  - 직원규모: {args.employees:,}명")
        print(f"  - 기준날짜: {args.date}\n")

        generator = EvidenceGenerator(
            output_dir=output_dir,
            company_name=args.company,
            company_type=args.type,
            employee_count=args.employees,
            base_date=args.date
        )

        print(f"[INFO] 증적자료 생성 중...\n")
        result = generator.generate_all(items)

        # 완료 요약
        print(f"\n" + "="*60)
        print("증적자료 생성 완료!")
        print("="*60)
        print(f"\n[결과]")
        print(f"- 생성된 파일: {result['generated']}개")
        print(f"- 생성 실패 (AI): {result['skipped']}개")
        print(f"- 생성 실패 (파일): {result['errors']}개")
        if result['encrypted'] > 0:
            print(f"- 개인정보 암호화: {result['encrypted']}개 항목")

        print(f"\n[통계]")
        print(f"- Excel: {result['format_stats'].get('xlsx', 0)}개")
        print(f"- Word: {result['format_stats'].get('docx', 0)}개")
        print(f"- PDF: {result['format_stats'].get('pdf', 0)}개")
        print(f"- Markdown: {result['format_stats'].get('md', 0)}개")

        print(f"\n[저장 위치]")
        print(f"{output_dir}/")

        print(f"\n[소요 시간]")
        print(f"{result['elapsed_time']:.1f}초")

        print("\n" + "="*60 + "\n")

        return 0

    except Exception as e:
        print(f"\n[ERROR] 에이전트 실행 중 오류 발생")
        print(f"  {str(e)}")
        return 1


if __name__ == '__main__':
    sys.exit(main())
