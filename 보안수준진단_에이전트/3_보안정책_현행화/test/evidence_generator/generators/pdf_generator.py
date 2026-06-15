#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PDF 생성기 - AI 데이터 완벽 반영 (한글 폰트 지원)"""

from pathlib import Path
from typing import Dict, Any, Optional
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm, inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import os
from .base_generator import BaseGenerator

# 한글 폰트 등록 (Windows 맑은 고딕)
try:
    font_path = "C:\\Windows\\Fonts\\malgun.ttf"
    if os.path.exists(font_path):
        pdfmetrics.registerFont(TTFont('KoreanFont', font_path))
        HAS_KOREAN_FONT = True
    else:
        HAS_KOREAN_FONT = False
except:
    HAS_KOREAN_FONT = False


class PDFGenerator(BaseGenerator):
    """PDF 파일 생성 - AI가 생성한 데이터 사용"""

    def generate(self, item_name: str, data: Dict[str, Any]) -> Optional[str]:
        """PDF 파일 생성"""
        try:
            filename = self._get_filename(item_name, ".pdf")
            filepath = self.output_dir / filename

            doc = SimpleDocTemplate(
                str(filepath),
                pagesize=A4,
                rightMargin=2*cm,
                leftMargin=2*cm,
                topMargin=2*cm,
                bottomMargin=2*cm
            )

            styles = getSampleStyleSheet()

            # 한글 폰트 이름 (사용 가능 여부에 따라)
            font_name = 'KoreanFont' if HAS_KOREAN_FONT else 'Helvetica'

            # 스타일 정의 (한글 폰트 적용)
            styles.add(ParagraphStyle(
                name='CustomTitle',
                parent=styles['Heading1'],
                fontName=font_name,
                fontSize=18,
                textColor=colors.HexColor('#366092'),
                spaceAfter=30,
                leading=22,
                alignment=1
            ))

            styles.add(ParagraphStyle(
                name='CustomHeading2',
                parent=styles['Heading2'],
                fontName=font_name,
                fontSize=12,
                spaceAfter=12,
                leading=16
            ))

            styles.add(ParagraphStyle(
                name='CustomNormal',
                parent=styles['Normal'],
                fontName=font_name,
                fontSize=10,
                leading=14,
                spaceAfter=10
            ))

            story = []

            # AI가 생성한 title
            title = data.get('title', item_name)
            story.append(Paragraph(title, styles['CustomTitle']))
            story.append(Spacer(1, 0.5*inch))

            # 메타데이터
            organization = data.get('organization', self.company_name)
            meta_data = [
                f"<b>기관명:</b> {organization}",
                f"<b>기준일:</b> {self.base_date}",
                f"<b>작성부서:</b> 보안정책팀",
                f"<b>문서분류:</b> 내부용",
                f"<b>버전:</b> 1.0"
            ]

            for meta in meta_data:
                story.append(Paragraph(meta, styles['CustomNormal']))
                story.append(Spacer(1, 0.15*inch))

            story.append(PageBreak())

            # AI가 생성한 섹션
            sections_data = data.get('sections', {})
            for idx, (section_title, section_content) in enumerate(sections_data.items(), 1):
                story.append(Paragraph(f'{idx}. {section_title}', styles['CustomHeading2']))
                story.append(Spacer(1, 0.2*inch))
                # 섹션 내용을 단락으로 나누어서 추가 (줄바꿈 처리)
                paragraphs = section_content.split('\n')
                for para in paragraphs:
                    if para.strip():
                        story.append(Paragraph(para.strip(), styles['CustomNormal']))
                        story.append(Spacer(1, 0.1*inch))
                story.append(Spacer(1, 0.3*inch))

            story.append(PageBreak())

            # 서명
            story.append(Paragraph('승인 및 서명', styles['CustomHeading2']))
            story.append(Spacer(1, 0.3*inch))

            sig_text = f"""
서명: ______________________<br/>
<br/>
날짜: {self.base_date}<br/>
<br/>
직책: 부서장
            """
            story.append(Paragraph(sig_text, styles['CustomNormal']))

            doc.build(story)

            # 파일 생성/업데이트 완료
            return filename

        except Exception as e:
            raise Exception(f"PDF 생성 실패: {str(e)}")
