#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Excel 생성기 - AI가 생성한 컬럼과 데이터를 반영"""

from pathlib import Path
from typing import Dict, Any, Optional
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from .base_generator import BaseGenerator


class ExcelGenerator(BaseGenerator):
    """Excel 파일 생성"""

    def generate(self, item_name: str, data: Dict[str, Any]) -> Optional[str]:
        """
        Excel 파일 생성
        AI가 생성한 컬럼과 데이터를 반영
        """
        try:
            filename = self._get_filename(item_name, ".xlsx")
            filepath = self.output_dir / filename

            wb = Workbook()
            ws = wb.active
            ws.title = "Data"

            # 스타일 정의
            header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
            header_font = Font(bold=True, color="FFFFFF", size=11)
            header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            thin_border = Border(
                left=Side(style='thin'),
                right=Side(style='thin'),
                top=Side(style='thin'),
                bottom=Side(style='thin')
            )

            # 메타데이터
            ws['A1'] = item_name
            ws['A1'].font = Font(bold=True, size=14)
            ws.merge_cells('A1:E1')

            ws['A2'] = f"기관: {self.company_name}"
            ws['A3'] = f"기준일: {self.base_date}"
            ws['A4'] = f"작성: 보안정책팀"

            # AI가 생성한 컬럼 사용 (문서마다 다름)
            data_start_row = 6
            columns = data.get('columns', [])

            if not columns:
                columns = ['번호', '항목', '내용', '상태', '비고']

            # 순번이 이미 포함되어 있는지 확인
            has_sequence = columns and columns[0] in ['순번', '번호', '항번']

            # 순번이 없으면 앞에 추가
            if not has_sequence:
                columns = ['순번'] + columns

            # 컬럼 헤더 작성
            for col_idx, header in enumerate(columns, 1):
                cell = ws.cell(row=data_start_row, column=col_idx)
                cell.value = header
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = header_alignment
                cell.border = thin_border

            # AI가 생성한 데이터 행 작성
            rows = data.get('rows', [])
            for row_idx, row_data in enumerate(rows, 1):
                current_row = data_start_row + row_idx

                if has_sequence:
                    # AI가 이미 순번을 포함했으면 그대로 사용
                    for col_idx, value in enumerate(row_data, 1):
                        cell = ws.cell(row=current_row, column=col_idx)
                        cell.value = value
                        cell.border = thin_border
                        cell.alignment = Alignment(wrap_text=True)
                else:
                    # 순번을 추가해야 함
                    cell = ws.cell(row=current_row, column=1)
                    cell.value = row_idx
                    cell.border = thin_border
                    cell.alignment = Alignment(wrap_text=True)

                    for col_idx, value in enumerate(row_data, 2):
                        cell = ws.cell(row=current_row, column=col_idx)
                        cell.value = value
                        cell.border = thin_border
                        cell.alignment = Alignment(wrap_text=True)

            # 열 너비 자동 조정
            for col_idx in range(1, len(columns) + 1):
                ws.column_dimensions[chr(64 + col_idx)].width = 18

            wb.save(filepath)

            # 파일 생성/업데이트 완료
            return filename

        except Exception as e:
            raise Exception(f"Excel 생성 실패: {str(e)}")
