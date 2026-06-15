#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Claude AI 서비스 - 증적자료 타입별 맞춤형 생성"""

import os
import json
import re
import logging
import random
from typing import Dict, Any, Tuple
from openai import OpenAI
from datetime import datetime, timedelta

# 로깅 설정
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('ai_debug.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class AIService:
    """Claude API를 통한 증적자료 데이터 생성"""

    # 아이템별 상세 분류 (항목별 맞춤형 컬럼 정의)
    ITEM_MAPPING = {
        # 로그/기록 (Excel - 시간계열 데이터)
        'log': {
            'format': 'xlsx',
            'items': {
                'DB 접근 로그': {'fields': ['순번', '시간', 'DB명', '사원ID', '쿼리타입', '대상테이블', '결과', '비고']},
                'CCTV·통제설비 운영 기록': {'fields': ['순번', '날짜', '시간', '기기명', '상태', '담당자', '확인내용', '비고']},
                '권한 부여·변경·회수 이력': {'fields': ['순번', '사원ID', '이름', '부서', '권한', '변경전', '변경후', '변경자', '변경일', '비고']},
                '반출입 기록': {'fields': ['순번', '날짜', '시간', '사원ID', '이름', '반출물품', '반출목적', '반입여부', '비고']},
                '방문자/출입 기록': {'fields': ['순번', '날짜', '시간', '방문자명', '방문목적', '방문부서', '인수인', '반출여부', '비고']},
                '사고 복구 기록': {'fields': ['순번', '날짜', '시간', '사고유형', '영향범위', '조치내용', '소요시간', '책임자', '비고']},
                '악성코드 점검 기록': {'fields': ['순번', '검사날짜', '검사시간', '검사대상', '검사결과', '적발건수', '조치결과', '비고']},
                '유지보수 기록': {'fields': ['순번', '날짜', '시간', '대상시스템', '유지보수내용', '작업자', '소요시간', '검수확인', '비고']},
                '이상징후 조치 기록': {'fields': ['순번', '발생일시', '이상징후', '영향시스템', '조치내용', '소요시간', '책임자', '결과', '비고']},
                '접근통제 기록': {'fields': ['순번', '날짜', '시간', '사원ID', '접근대상', '접근권한', '접근결과', '비고']},
                '저장매체 삭제·파기 기록': {'fields': ['순번', '파기날짜', '파기시간', '매체종류', '용량', '파기방식', '참관자', '검수확인', '비고']},
                '교육 이수 기록': {'fields': ['순번', '사원ID', '이름', '부서', '교육명', '이수율', '이수일자', '강사', '비고']},
                '관리자 계정 권한 설정 내역': {'fields': ['순번', '사원ID', '이름', '직급', '권한', '부여일', '부여자', '권한범위', '비고']},
            }
        },
        # 로그 - IP/기술 정보 필요
        'log_with_ip': {
            'format': 'xlsx',
            'items': {
                '서버/네트워크/보안시스템 접근 대상 목록': {'fields': ['순번', '시간', 'IP주소', '사용자', '포트', '액션', '결과', '비고']}
            }
        },
        # 목록/대장 (Excel - 정적 데이터)
        'list': {
            'format': 'xlsx',
            'items': {
                'IP 관리대장': {'fields': ['순번', 'IP주소', '호스트명', '용도', '담당부서', '담당자', '할당일', '비고']},
                '계정 권한 목록': {'fields': ['순번', '사원ID', '이름', '부서', '계정ID', '권한레벨', '할당일', '비고']},
                '사용자 계정 목록': {'fields': ['순번', '계정ID', '사원ID', '이름', '부서', '직급', '계정상태', '비고']},
                '출입권한 목록': {'fields': ['순번', '사원ID', '이름', '부서', '출입구역', '권한레벨', '유효기간', '비고']},
                '암호화 대상 분류표': {'fields': ['순번', '시스템명', '데이터종류', '민감도', '암호화여부', '암호화방식', '담당자', '비고']},
                '자산·서비스 목록': {'fields': ['순번', '자산ID', '자산명', '자산유형', '보유부서', '취득일', '상태', '비고']},
                '위원회 구성 현황': {'fields': ['순번', '위원회명', '직책', '사원ID', '이름', '부서', '임기', '비고']},
                'NTP 설정 내역': {'fields': ['순번', '서버명', 'IP주소', '시간서버', '동기화주기', '정확도', '마지막동기화', '비고']},
            }
        },
        # 정책/기준서 (Word - 상세 문서)
        'policy': {
            'format': 'docx',
            'sections': ['목적', '정책 내용', '대상 시스템', '책임자', '검토 주기'],
            'items': ['DB 접근통제 정책서', 'IP주소 관리정책', 'NAC/방화벽 정책',
                     '계정 및 권한관리 절차서', '보안시스템 운영절차서', '시스템 접근통제 정책',
                     '악성코드 대응 정책', '원격접속 인증 정책', '인증수단 관리정책']
        },
        # 계획서 (Word - 상세 문서)
        'plan': {
            'format': 'docx',
            'sections': ['목적', '대상 범위', '일정/타임라인', '소요 자원', '예상 결과', '위험 요소'],
            'items': ['DR 계획서', '재해복구 계획서', '연간 교육 계획', '연간 운영 계획',
                     '안전성 확보조치 계획', '비상대응훈련 계획 및 결과보고서']
        },
        # 절차서 (Word)
        'procedure': {
            'format': 'docx',
            'sections': ['목적', '대상', '사전조건', '절차 단계', '담당자', '예외 처리'],
            'items': ['계약 관리 절차서', '긴급파기 절차서', '보안 위반 조치 절차서',
                     '자산 폐기 절차서', '출입통제 절차서']
        },
        # 보고서 (PDF - 공식 문서)
        'report': {
            'format': 'pdf',
            'sections': ['제목', '요약', '검토 기간', '주요 내용', '발견사항', '권고사항'],
            'items': ['정기 점검 보고서', '취약점 분석·평가 보고서', '자체 보안성심의 결과보고서',
                     '복구 목표 및 결과 보고서', '서비스 영향 검토서', '연계 시스템 보안성 검토서']
        },
        # 회의록 (Word)
        'meeting': {
            'format': 'docx',
            'sections': ['참석자', '의제', '논의 내용', '결정사항', '액션 아이템'],
            'items': ['위원회 회의록']
        },
        # 구성도/설계 (Markdown - 텍스트 기반)
        'diagram': {
            'format': 'md',
            'sections': ['개요', '시스템 구성', '주요 컴포넌트', '연결 관계', '보안 경계'],
            'items': ['SIEM/모니터링 구성도', '네트워크 구성도', '보안장비 구성도',
                     '시스템 구성도', '전산실 네트워크 구성도', '인프라 구성도']
        },
        # 기타 문서
        'document': {
            'format': 'docx',
            'sections': ['개요', '주요 내용', '현황', '비고'],
            'items': ['개선 조치 이력', '공급업체 관리 문서', '구역별 보호대책 문서',
                     '내부통제 기준 문서', '네트워크 분리 현황', '보관함/보관구역 운영기준',
                     '보안대책 문서', '예산·인력 배정 권한 문서', '전담반 구성 문서']
        }
    }

    # 회사 유형별 특성
    COMPANY_CHARACTERISTICS = {
        '은행': {
            'keywords': ['거래', '송금', '계좌', '환전', '금리', '대출', '여신', '수신'],
            'roles': ['거래담당자', '거래팀장', '환전담당', '여신심사자'],
            'systems': ['계좌관리시스템', '거래시스템', '환전시스템', '여신시스템', '고객관리시스템']
        },
        '금융기관': {
            'keywords': ['투자', '펀드', '증권', '포트폴리오', '수익률', '배당'],
            'roles': ['투자담당자', '펀드매니저', '리스크관리자', '영업담당'],
            'systems': ['투자관리시스템', '거래플랫폼', '분석시스템', '보고시스템']
        },
        '공공기관': {
            'keywords': ['민원', '공시', '감시', '신청', '인가', '허가', '검사'],
            'roles': ['민원담당자', '감사자', '승인담당', '시스템관리자'],
            'systems': ['민원관리시스템', '공시시스템', '감시시스템', '문서관리시스템']
        },
        '해외기업': {
            'keywords': ['global', 'international', 'compliance', 'audit', 'export'],
            'roles': ['Manager', 'Director', 'Coordinator', 'Administrator'],
            'systems': ['Enterprise System', 'Global Platform', 'Analytics', 'Reporting']
        }
    }

    def __init__(self):
        """AI 서비스 초기화"""
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            raise ValueError("OPENAI_API_KEY 환경변수가 설정되지 않았습니다")

        self.client = OpenAI(api_key=api_key)
        self.model = "gpt-4.1-mini"

    def _classify_item_type(self, item_name: str) -> str:
        """94개 항목 명시적 분류 (하드코딩)"""
        # Excel - 로그/기록/내역 (log)
        log_items = {
            'CCTV·통제설비 운영 기록', 'NTP 설정 내역', '개선 조치 이력',
            '관리자 계정 권한 설정 내역', '교육 이수 기록', '권한 부여·변경·회수 이력',
            '기기 등록·승인 내역', '내부 규정 개정 이력', '반출입 기록',
            '방문자/출입 기록', '사고 복구 기록', '서비스 차단 설정 내역',
            '시설 점검 기록', '악성코드 점검 기록', '외부자 교육 내역',
            '유지보수 기록', '이상징후 조치 기록', '저장매체 삭제·파기 기록',
            '접근통제 기록', '프록시/방화벽/웹게이트웨이 로그'
        }

        # Excel - DB 로그 (log_with_db)
        log_db_items = {'DB 접근 로그'}

        # Excel - 목록/대장 (list)
        list_items = {
            'IP 관리대장', '개인정보 처리 시스템 목록', '계정 권한 목록',
            '네트워크 분리 현황', '사용자 계정 목록', '서버/네트워크/보안시스템 접근 대상 목록',
            '시스템·DB·문서 자산 현황', '암호화 대상 분류표', '위원회 구성 현황',
            '유지보수관리대장', '자산·서비스 목록', '출입권한 목록', '직무 분리 기준서',
            '키 관리대장', '형상관리 시스템 권한 목록'
        }

        # Word - 정책 (policy)
        policy_items = {
            'DB 접근통제 정책서', 'IP주소 관리정책', 'NAC/방화벽 정책',
            '계정·거래 잠금 정책', '관리자 권한 정책', '단말기 보안 정책',
            '망분리 정책서', '보조저장매체 관리정책', '원격접속 인증 정책',
            '웹/애플리케이션 차단 정책', '응용프로그램 권한 정책', '인증수단 관리정책',
            '인터넷 접속 통제 정책서', '클라우드 보안정책', '키 관리정책'
        }

        # Word - 절차서 (procedure)
        procedure_items = {
            '계약 관리 절차서', '계정 및 권한관리 절차서', '긴급파기 절차서',
            '보안 위반 조치 절차서', '보안시스템 운영절차서', '자산 폐기 절차서',
            '출입통제 절차서', '침해사고 대응 절차서'
        }

        # Word - 계획서 (plan)
        plan_items = {
            'DR 계획서', '비상대응훈련 계획 및 결과보고서', '안전성 확보조치 계획',
            '연간 교육 계획', '연간 운영 계획', '재해복구 계획서', '취약점 점검 계획'
        }

        # Word - 문서 (document)
        document_items = {
            '공급업체 관리 문서', '구역별 보호대책 문서', '내부통제 기준 문서',
            '보관함/보관구역 운영기준', '보안대책 문서', '비밀번호/생체정보 운영기준',
            '예산·인력 배정 권한 문서', '유지보수 계약서', '재해 시나리오 문서',
            '재해복구센터 운영 문서', '전담반 구성 문서'
        }

        # Word - 회의록 (meeting)
        meeting_items = {'위원회 회의록'}

        # PDF - 보고서 (report)
        report_items = {
            '복구 목표 및 결과 보고서', '서비스 영향 검토서', '연계 시스템 보안성 검토서',
            '자체 보안성심의 결과보고서', '정기 점검 보고서', '취약점 분석·평가 계약서',
            '취약점 분석·평가 보고서'
        }

        # Markdown - 구성도 (diagram)
        diagram_items = {
            'SIEM/모니터링 구성도', '네트워크 구성도', '보안장비 구성도',
            '시스템 구성도', '인프라 구성도', '전산실 네트워크 구성도'
        }

        # 분류 및 반환
        if item_name in log_items:
            return 'log'
        elif item_name in log_db_items:
            return 'log_with_db'
        elif item_name in list_items:
            return 'list'
        elif item_name in policy_items:
            return 'policy'
        elif item_name in procedure_items:
            return 'procedure'
        elif item_name in plan_items:
            return 'plan'
        elif item_name in document_items:
            return 'document'
        elif item_name in meeting_items:
            return 'meeting'
        elif item_name in report_items:
            return 'report'
        elif item_name in diagram_items:
            return 'diagram'

        # 폴백 (누락된 항목)
        return 'document'

    def _get_company_context(self, company_type: str) -> Dict[str, Any]:
        """회사 유형별 컨텍스트 반환"""
        return self.COMPANY_CHARACTERISTICS.get(company_type, {
            'keywords': ['보안', '정책', '절차'],
            'roles': ['담당자', '팀장', '관리자'],
            'systems': ['시스템', '플랫폼', '도구']
        })

    def _get_employee_context(self, employee_count: int) -> str:
        """직원 규모에 따른 컨텍스트"""
        if employee_count < 500:
            return "소규모 기관으로 본점 중심, 전산팀 포함"
        elif employee_count < 2000:
            return "중규모 금융기관으로 본점, 전산센터, 영업점 분산"
        elif employee_count < 5000:
            return "대형 금융기관으로 본점, 전산센터, 다수 영업점"
        else:
            return "초대형 금융기관으로 본부, 전산센터, 다중 지역 영업점"

    def _generate_employee_ids(self, employee_count: int, base_year: int = 2026) -> list:
        """사원 ID 생성 (입행년도 2자리 + 랜덤 5자리)"""
        year_code = str(base_year)[-2:]
        ids = []
        seen = set()
        while len(ids) < employee_count:
            random_part = str(random.randint(10000, 99999))
            employee_id = f"{year_code}{random_part}"
            if employee_id not in seen:
                ids.append(employee_id)
                seen.add(employee_id)
        return ids

    def _get_organization_structure(self, employee_count: int) -> Dict[str, int]:
        """조직 구조별 직원 배분"""
        if employee_count < 500:
            return {"본점": int(employee_count * 0.8), "전산팀": int(employee_count * 0.2)}
        elif employee_count < 2000:
            return {"본점": int(employee_count * 0.5), "전산센터": int(employee_count * 0.2), "영업점": int(employee_count * 0.3)}
        elif employee_count < 5000:
            return {"본점": int(employee_count * 0.4), "전산센터": int(employee_count * 0.15), "영업점": int(employee_count * 0.45)}
        else:
            return {"본부": int(employee_count * 0.3), "전산센터": int(employee_count * 0.15), "영업점": int(employee_count * 0.55)}

    def _generate_sample_ips(self, count: int) -> list:
        """샘플 IP 주소 생성"""
        ips = []
        for i in range(count):
            ip = f"192.168.{i // 256}.{i % 256}"
            ips.append(ip)
        return ips

    def _generate_sample_dbs(self) -> list:
        """샘플 DB 이름 생성"""
        return ["MAIN_DB", "USER_DB", "LOG_DB", "BACKUP_DB", "ANALYTICS_DB", "REPORT_DB"]

    def _get_item_fields(self, item_name: str, item_type: str) -> list:
        """아이템의 맞춤형 컬럼 반환"""
        type_mapping = self.ITEM_MAPPING.get(item_type, {})
        items = type_mapping.get('items', {})

        # items가 딕셔너리인 경우 (새로운 구조)
        if isinstance(items, dict):
            if item_name in items:
                return items[item_name].get('fields', [])
        # items가 리스트인 경우 (기존 구조) - 호환성 유지
        elif isinstance(items, list):
            if item_name in items:
                return type_mapping.get('fields', [])

        # 기본값
        return ['순번', '항목', '내용', '상태', '비고']

    def _build_prompt(self, item_name: str, company_name: str, company_type: str, employee_count: int) -> str:
        """아이템별 맞춤형 프롬프트 생성"""
        item_type = self._classify_item_type(item_name)
        company_context = self._get_company_context(company_type)
        org_structure = self._get_organization_structure(employee_count)

        base_prompt = f"""
당신은 금융보안 전문가입니다. 다음 증적자료를 생성해주세요.

**기본 정보:**
- 증적자료: {item_name}
- 회사명: {company_name}
- 회사유형: {company_type}
- 직원규모: {employee_count:,}명 (조직: {', '.join([f'{d}: {c}명' for d, c in org_structure.items()])})
- 기준날짜: 2026-06-11
- 사원 ID 형식: 26[5자리 랜덤숫자] (예: 2601234, 2656789)

**회사 특성:**
- 주요 용어: {', '.join(company_context.get('keywords', []))}
- 주요 역할: {', '.join(company_context.get('roles', []))}
- 관련 시스템: {', '.join(company_context.get('systems', []))}
"""

        # 타입별 상세 지시
        if item_type == 'log':
            # Excel은 최대 50행으로 제한 (토큰 초과 방지)
            max_rows = min(50, employee_count)
            item_fields = self._get_item_fields(item_name, item_type)
            columns_json = json.dumps(item_fields, ensure_ascii=False)
            return base_prompt + f"""
**[로그/기록 형식 - Excel]**
필수 컬럼: {', '.join(item_fields)}
- 정확히 {max_rows}행의 실제 데이터 생성
- 다양한 부서(본점, 전산센터, 영업점)의 사원들이 고르게 포함
- 시간 형식: YYYY-MM-DD HH:MM:SS (시간/날짜 컬럼이 있는 경우)
- 실제 금융 거래, 시스템 접근, 권한 변경 등의 현실적인 내용
- 부서: 본점, 전산센터, 영업점, 영업점-{company_name} 등

JSON 응답 형식:
{{
  "file_format": "xlsx",
  "data": {{
    "columns": {columns_json},
    "rows": [[데이터], ...]
  }}
}}
"""

        elif item_type == 'log_with_ip':
            sample_ips = self._generate_sample_ips(10)
            return base_prompt + f"""
**[로그/기록 형식 (IP 포함) - Excel]**
필수 컬럼: 순번, 시간, IP주소, 사용자, 포트, 액션, 결과, 비고
- 총 {employee_count}행 이상의 데이터
- IP 주소는 실제 회사 네트워크 범위 (예: {sample_ips[0]}, {sample_ips[1]} 등)
- 포트: 22 (SSH), 3389 (RDP), 443 (HTTPS), 1433 (MSSQL), 5432 (PostgreSQL), 3306 (MySQL) 등
- 액션: 연결 시도, 인증, 데이터 전송, 연결 종료 등

JSON 응답 형식:
{{
  "file_format": "xlsx",
  "data": {{
    "columns": ["순번", "시간", "IP주소", "사용자", "포트", "액션", "결과", "비고"],
    "rows": [[1, "2026-06-11 09:15:00", "{sample_ips[0]}", "admin", "22", "SSH 접속", "성공", "-"], ...]
  }}
}}
"""

        elif item_type == 'log_with_db':
            sample_dbs = self._generate_sample_dbs()
            # Excel은 최대 50행으로 제한 (토큰 초과 방지)
            max_rows = min(50, employee_count)
            item_fields = self._get_item_fields(item_name, item_type)
            columns_json = json.dumps(item_fields, ensure_ascii=False)
            return base_prompt + f"""
**[로그/기록 형식 (DB 포함) - Excel]**
필수 컬럼: {', '.join(item_fields)}
- 정확히 {max_rows}행의 데이터
- DB명: {', '.join(sample_dbs)}
- 쿼리타입: SELECT, INSERT, UPDATE, DELETE, EXECUTE 등
- 대상테이블: 고객테이블, 거래테이블, 계좌테이블, 관리자테이블 등

JSON 응답 형식:
{{
  "file_format": "xlsx",
  "data": {{
    "columns": {columns_json},
    "rows": [[데이터], ...]
  }}
}}
"""

        elif item_type == 'list':
            # Excel은 최대 50행으로 제한 (토큰 초과 방지)
            max_rows = min(50, employee_count)
            item_fields = self._get_item_fields(item_name, item_type)
            columns_json = json.dumps(item_fields, ensure_ascii=False)
            return base_prompt + f"""
**[목록/대장 형식 - Excel]**
필수 컬럼: {', '.join(item_fields)}
- 정확히 {max_rows}행의 실제 데이터
- 다양한 부서의 직원들 포함
- 항목에 맞는 적절한 데이터 포함

JSON 응답 형식:
{{
  "file_format": "xlsx",
  "data": {{
    "columns": {columns_json},
    "rows": [[데이터], ...]
  }}
}}
"""

        elif item_type == 'policy':
            return base_prompt + f"""
**[정책/기준서 형식 - Word 문서]**
필수 섹션: 1. 목적 2. 정책 내용(3-5개 항목) 3. 대상 시스템/범위 4. 책임자 5. 검토 주기
- 3-4페이지 분량
- 구체적인 금융권 내용
- {company_name}의 시스템과 프로세스 포함

JSON 응답 형식:
{{
  "file_format": "docx",
  "data": {{
    "title": "{item_name}",
    "organization": "{company_name}",
    "sections": {{
      "목적": "본 정책은...",
      "정책 내용": "1. 기본 원칙: ...",
      "대상 시스템": "...",
      "책임자": "...",
      "검토 주기": "..."
    }}
  }}
}}
"""

        elif item_type == 'plan':
            return base_prompt + f"""
**[계획서 형식 - Word 문서]**
필수 섹션: 1. 목적 2. 대상 범위 3. 일정/타임라인 4. 소요 자원 5. 예상 결과 6. 위험 요소
- 3-4페이지 분량
- 구체적인 실행 계획과 일정 포함
- 담당 부서와 책임자 명시

JSON 응답 형식:
{{
  "file_format": "docx",
  "data": {{
    "title": "{item_name}",
    "organization": "{company_name}",
    "sections": {{
      "목적": "본 계획의 목적은...",
      "대상 범위": "...",
      "일정": "2026-06-11 ~ 2026-12-31",
      "소요 자원": "...",
      "예상 결과": "...",
      "위험 요소": "..."
    }}
  }}
}}
"""

        elif item_type == 'procedure':
            return base_prompt + f"""
**[절차서 형식 - Word 문서]**
필수 섹션: 1. 목적 2. 대상 3. 사전 조건 4. 절차 단계(5-8단계) 5. 담당자 6. 예외 처리
- 3-4페이지 분량
- 단계별 상세한 지시사항
- 각 단계별 담당자와 예상 소요 시간

JSON 응답 형식:
{{
  "file_format": "docx",
  "data": {{
    "title": "{item_name}",
    "organization": "{company_name}",
    "sections": {{
      "목적": "...",
      "절차 단계": "1단계: ..., 2단계: ...",
      "담당자": "...",
      "예외 처리": "..."
    }}
  }}
}}
"""

        elif item_type == 'report':
            return base_prompt + f"""
**[보고서 형식 - PDF 문서]**
필수 섹션: 1. 제목/요약 2. 검토 기간 3. 주요 내용(3-5개) 4. 발견사항 5. 권고사항
- 3-4페이지 분량
- 공식적인 보고서 형식
- 정량적 데이터와 결론 포함

JSON 응답 형식:
{{
  "file_format": "pdf",
  "data": {{
    "title": "{item_name}",
    "organization": "{company_name}",
    "sections": {{
      "요약": "본 보고서는...",
      "검토 기간": "2026-01-01 ~ 2026-06-11",
      "주요 내용": "...",
      "발견사항": "...",
      "권고사항": "..."
    }}
  }}
}}
"""

        elif item_type == 'meeting':
            return base_prompt + f"""
**[회의록 형식 - Word 문서]**
필수 섹션: 1. 참석자 2. 의제 3. 논의 내용 4. 결정사항 5. 액션 아이템
- 2-3페이지 분량
- 구체적인 참석자와 논의 내용
- 후속 조치 항목 명확히

JSON 응답 형식:
{{
  "file_format": "docx",
  "data": {{
    "title": "{item_name}",
    "organization": "{company_name}",
    "sections": {{
      "참석자": "...",
      "의제": "...",
      "논의 내용": "...",
      "결정사항": "...",
      "액션 아이템": "..."
    }}
  }}
}}
"""

        elif item_type == 'diagram':
            return base_prompt + f"""
**[구성도/설계 형식 - Markdown]**
필수 섹션: 1. 개요 2. 시스템 구성 3. 주요 컴포넌트 4. 연결 관계 5. 보안 경계
- 명확한 텍스트 기반 설명
- ASCII 다이어그램이나 마크다운 테이블 활용
- 각 컴포넌트의 역할과 기능 설명

JSON 응답 형식:
{{
  "file_format": "md",
  "data": {{
    "title": "{item_name}",
    "organization": "{company_name}",
    "sections": {{
      "개요": "본 시스템은...",
      "시스템 구성": "...",
      "주요 컴포넌트": "...",
      "연결 관계": "...",
      "보안 경계": "..."
    }}
  }}
}}
"""

        else:  # document
            return base_prompt + f"""
**[일반 문서 형식 - Word]**
필수 섹션: 1. 개요 2. 주요 내용 3. 현황 4. 비고
- 2-3페이지 분량
- {company_name}의 실제 상황을 반영한 구체적인 내용

JSON 응답 형식:
{{
  "file_format": "docx",
  "data": {{
    "title": "{item_name}",
    "organization": "{company_name}",
    "sections": {{
      "개요": "...",
      "주요 내용": "...",
      "현황": "...",
      "비고": "..."
    }}
  }}
}}
"""

    def classify_and_generate(
        self,
        item_name: str,
        company_name: str,
        company_type: str,
        employee_count: int
    ) -> Dict[str, Any]:
        """증적자료 항목에 대해 AI가 분류하고 샘플 데이터 생성"""
        prompt = self._build_prompt(item_name, company_name, company_type, employee_count)

        try:
            logger.debug(f"[{item_name}] AI 요청 시작")

            response = self.client.chat.completions.create(
                model=self.model,
                max_tokens=4000,
                messages=[{"role": "user", "content": prompt}]
            )

            result_text = response.choices[0].message.content
            logger.debug(f"[{item_name}] AI 응답: {result_text[:500]}...")

            # JSON 추출 (코드 블록 안에 있을 수 있음)
            json_match = re.search(r'\{[\s\S]*\}', result_text)
            if json_match:
                result_text = json_match.group(0)

            result = json.loads(result_text)
            logger.debug(f"[{item_name}] 파싱 성공. 파일형식: {result.get('file_format')}")
            return result

        except json.JSONDecodeError as e:
            logger.error(f"[{item_name}] JSON 파싱 오류: {str(e)}")
            raise Exception(f"AI JSON 파싱 실패: {str(e)}")
        except Exception as e:
            logger.error(f"[{item_name}] AI 호출 실패: {str(e)}")
            raise Exception(f"AI 데이터 생성 실패: {str(e)}")
