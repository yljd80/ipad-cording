#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""기본 생성기 클래스"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, Any, Optional


class BaseGenerator(ABC):
    """증적자료 생성 기본 클래스"""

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

    @abstractmethod
    def generate(self, item_name: str, data: Dict[str, Any]) -> Optional[str]:
        """
        증적자료 생성

        Args:
            item_name: 증적자료 이름
            data: AI가 생성한 데이터

        Returns:
            생성된 파일명 (상대경로)
        """
        pass

    def _sanitize_filename(self, name: str) -> str:
        """파일명 정제"""
        invalid_chars = '<>:"|?*\\/()[]'
        for char in invalid_chars:
            name = name.replace(char, '')
        name = name.replace(' ', '_')
        name = name.rstrip('.')
        if not name:
            name = 'document'
        return name

    def _get_filename(self, item_name: str, extension: str) -> str:
        """파일명 생성 (회사명 + 항목명 + 확장자)"""
        sanitized_item = self._sanitize_filename(item_name)
        sanitized_company = self._sanitize_filename(self.company_name)
        return f"{sanitized_company}_{sanitized_item}{extension}"
