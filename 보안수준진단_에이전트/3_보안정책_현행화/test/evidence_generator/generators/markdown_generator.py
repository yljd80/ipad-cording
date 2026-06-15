#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Markdown 생성기 - AI 데이터 완벽 반영"""

from pathlib import Path
from typing import Dict, Any, Optional
from .base_generator import BaseGenerator


class MarkdownGenerator(BaseGenerator):
    """Markdown 파일 생성 - AI가 생성한 데이터 사용"""

    def generate(self, item_name: str, data: Dict[str, Any]) -> Optional[str]:
        """Markdown 파일 생성"""
        try:
            filename = self._get_filename(item_name, ".md")
            filepath = self.output_dir / filename

            # AI가 생성한 데이터 사용
            title = data.get('title', item_name)
            organization = data.get('organization', self.company_name)
            content = data.get('content', '')
            sections = data.get('sections', {})

            lines = []

            # 제목
            lines.append(f"# {title}\n")

            # 메타데이터
            lines.append("## 문서 정보\n")
            lines.append("| 항목 | 내용 |")
            lines.append("|------|------|")
            lines.append(f"| 기관명 | {organization} |")
            lines.append(f"| 기준일 | {self.base_date} |")
            lines.append(f"| 작성부서 | 보안정책팀 |")
            lines.append(f"| 문서분류 | 내부용 |")
            lines.append(f"| 버전 | 1.0 |\n")

            # 콘텐츠 (있으면)
            if content:
                lines.append("## 개요\n")
                # 단락 처리: 줄바꿈으로 단락 나누기
                paragraphs = content.split('\n')
                for para in paragraphs:
                    if para.strip():
                        lines.append(para.strip())
                lines.append("")

            # 섹션 (구성도/설계 문서 형식)
            if sections:
                for idx, (section_title, section_content) in enumerate(sections.items(), 1):
                    lines.append(f"## {idx}. {section_title}\n")
                    # 섹션 내용을 줄바꿈으로 단락 처리
                    paragraphs = section_content.split('\n')
                    for para in paragraphs:
                        if para.strip():
                            lines.append(para.strip())
                    lines.append("")

            # 서명
            lines.append("---\n")
            lines.append("## 승인 및 서명\n")
            lines.append(f"서명: ______________________\n")
            lines.append(f"날짜: {self.base_date}\n")
            lines.append(f"직책: 부서장\n")

            # 파일 생성/업데이트
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write('\n'.join(lines))

            # 파일 생성/업데이트 완료
            return filename

        except Exception as e:
            raise Exception(f"Markdown 생성 실패: {str(e)}")
