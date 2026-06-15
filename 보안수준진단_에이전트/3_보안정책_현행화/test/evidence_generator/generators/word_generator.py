#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Word 생성기 - AI 데이터 완벽 반영"""

from pathlib import Path
from typing import Dict, Any, Optional
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from .base_generator import BaseGenerator


class WordGenerator(BaseGenerator):
    """Word 파일 생성 - AI가 생성한 title, organization, sections 모두 사용"""

    def generate(self, item_name: str, data: Dict[str, Any]) -> Optional[str]:
        """Word 파일 생성"""
        try:
            filename = self._get_filename(item_name, ".docx")
            filepath = self.output_dir / filename

            doc = Document()

            # 페이지 설정
            sections = doc.sections
            section = sections[0]
            section.top_margin = Inches(1)
            section.bottom_margin = Inches(1)
            section.left_margin = Inches(1)
            section.right_margin = Inches(1)

            # AI가 생성한 title 사용
            title = data.get('title', item_name)
            title_para = doc.add_paragraph()
            title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            title_run = title_para.add_run(title)
            title_run.font.size = Pt(20)
            title_run.font.bold = True
            title_run.font.color.rgb = RGBColor(54, 96, 146)

            # 메타데이터
            doc.add_paragraph()
            organization = data.get('organization', self.company_name)
            meta_data = [
                f"기관명: {organization}",
                f"기준일: {self.base_date}",
                f"작성부서: 보안정책팀",
                f"문서분류: 내부용",
                f"버전: 1.0"
            ]
            for meta in meta_data:
                p = doc.add_paragraph(meta)
                p.paragraph_format.left_indent = Inches(0.5)

            doc.add_page_break()

            # AI가 생성한 섹션 모두 사용
            sections_data = data.get('sections', {})
            for idx, (section_title, section_content) in enumerate(sections_data.items(), 1):
                doc.add_heading(f'{idx}. {section_title}', level=1)
                doc.add_paragraph(section_content)
                doc.add_paragraph()

            doc.add_page_break()

            # 서명
            doc.add_heading('승인 및 서명', level=2)
            doc.add_paragraph()

            sig_text = doc.add_paragraph()
            sig_text.add_run("서명: ______________________\n")
            sig_text.add_run(f"날짜: {self.base_date}\n")
            sig_text.add_run("직책: 부서장")

            doc.save(filepath)

            # 파일 생성/업데이트 완료
            return filename

        except Exception as e:
            raise Exception(f"Word 생성 실패: {str(e)}")
