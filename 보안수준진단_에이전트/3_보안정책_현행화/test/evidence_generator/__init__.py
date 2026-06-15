#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""증적자료 생성 에이전트 - 메인 클래스"""

from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

from .ai_service import AIService
from .parallel_handler import ParallelHandler
from .generators.excel_generator import ExcelGenerator
from .generators.word_generator import WordGenerator
from .generators.pdf_generator import PDFGenerator
from .generators.markdown_generator import MarkdownGenerator


class EvidenceGenerator:
    """증적자료 생성 메인 에이전트"""

    def __init__(
        self,
        output_dir: Path,
        company_name: str,
        company_type: str,
        employee_count: int,
        base_date: str
    ):
        """
        Args:
            output_dir: 출력 디렉토리
            company_name: 회사명
            company_type: 회사 유형
            employee_count: 직원 규모
            base_date: 기준 날짜
        """
        self.output_dir = Path(output_dir)
        self.company_name = company_name
        self.company_type = company_type
        self.employee_count = employee_count
        self.base_date = base_date

        # 서비스 초기화
        try:
            self.ai_service = AIService()
        except ValueError as e:
            raise ValueError(str(e))

        self.parallel_handler = ParallelHandler(max_workers=10)

        # 통계
        self.stats = {
            'generated': 0,
            'skipped': 0,
            'errors': 0,
            'encrypted': 0,
            'format_stats': {'xlsx': 0, 'docx': 0, 'pdf': 0, 'md': 0}
        }
        self.start_time = None

    def _process_item(self, item_name: str) -> Dict[str, Any]:
        """
        단일 항목 처리
        AI가 증적자료 이름을 보고 자동 판단 → 파일 형식 + 데이터 생성
        """
        try:
            # AI: 증적자료 이름만 보고 자동 판단
            ai_result = self.ai_service.classify_and_generate(
                item_name=item_name,
                company_name=self.company_name,
                company_type=self.company_type,
                employee_count=self.employee_count
            )

            # AI 분류 결과를 무시하고 정확한 분류 사용
            item_type = self.ai_service._classify_item_type(item_name)
            type_to_format = {
                'log': 'xlsx', 'log_with_ip': 'xlsx', 'log_with_db': 'xlsx',
                'list': 'xlsx',
                'policy': 'docx', 'procedure': 'docx', 'plan': 'docx',
                'document': 'docx', 'meeting': 'docx',
                'report': 'pdf',
                'diagram': 'md'
            }
            file_format = type_to_format.get(item_type, 'docx')
            data = ai_result.get('data', {})

            # 파일 형식에 맞는 생성기 선택
            generator = self._get_generator(file_format)

            # 파일 생성 (AI가 생성한 데이터 사용)
            filename = generator.generate(item_name, data)

            if filename:
                logger.info(f"[{item_name}] 파일 생성 성공: {filename}")
                return {
                    'status': 'success',
                    'filename': filename,
                    'format': file_format,
                    'item': item_name
                }
            else:
                logger.warning(f"[{item_name}] 파일 생성 실패")
                return {
                    'status': 'error',
                    'item': item_name,
                    'error': '파일 생성 실패'
                }

        except Exception as e:
            # AI 호출 실패 시 스킵
            error_str = str(e)
            logger.error(f"[{item_name}] 예외 발생: {error_str}")
            if 'AI' in error_str or 'api' in error_str.lower():
                return {
                    'status': 'skipped',
                    'item': item_name,
                    'reason': error_str
                }
            else:
                return {
                    'status': 'error',
                    'item': item_name,
                    'error': error_str
                }

    def _get_generator(self, file_format: str):
        """파일 형식에 맞는 생성기 반환"""
        generator_map = {
            'xlsx': ExcelGenerator,
            'docx': WordGenerator,
            'pdf': PDFGenerator,
            'md': MarkdownGenerator
        }

        generator_class = generator_map.get(file_format, ExcelGenerator)
        return generator_class(
            output_dir=self.output_dir,
            company_name=self.company_name,
            company_type=self.company_type,
            employee_count=self.employee_count,
            base_date=self.base_date
        )

    def _on_progress(self, current: int, total: int, item_name: str):
        """진행 상황 콜백"""
        percentage = (current / total) * 100
        print(f"Progress: {current}/{total} ({percentage:.1f}%) - {item_name}")

    def generate_all(self, items: List[str]) -> Dict[str, Any]:
        """
        모든 증적자료 생성 (병렬 처리)

        Args:
            items: 증적자료 이름 리스트

        Returns:
            {
                'generated': 생성된 개수,
                'skipped': 스킵된 개수,
                'errors': 오류 개수,
                'encrypted': 암호화된 항목,
                'format_stats': 형식별 통계,
                'elapsed_time': 소요 시간
            }
        """
        self.start_time = datetime.now()

        # 병렬 처리 (10개씩 동시 처리)
        result = self.parallel_handler.process_items(
            items=items,
            process_func=self._process_item,
            on_progress=self._on_progress
        )

        # 결과 집계
        for item_result in result['results']:
            if item_result['status'] == 'success':
                self.stats['generated'] += 1
                file_format = item_result.get('format', 'xlsx')
                self.stats['format_stats'][file_format] = self.stats['format_stats'].get(file_format, 0) + 1
            elif item_result['status'] == 'skipped':
                self.stats['skipped'] += 1
            elif item_result['status'] == 'error':
                self.stats['errors'] += 1

        # 소요 시간 계산
        elapsed_time = (datetime.now() - self.start_time).total_seconds()
        self.stats['elapsed_time'] = elapsed_time

        return self.stats
