"""4단계: 구조화된 출력 및 검증 (Structured Output & Validation)

추출된 데이터의 유효성 검증 및 데이터 품질 평가해요.
"""

from typing import Dict, Any, List, Tuple
from datetime import datetime
import re
from src.utils.logger import logger


class DataValidator:
    """추출된 데이터 검증"""

    # 유효한 심각도 레벨
    VALID_SEVERITIES = ['Critical', 'High', 'Medium', 'Low', 'Unknown']

    # 유효한 공격 벡터
    VALID_ATTACK_VECTORS = ['Network', 'Adjacent', 'Local', 'Physical', '']

    # 유효한 공격 유형
    VALID_ATTACK_TYPES = [
        'RCE', 'Privilege Escalation', 'DoS', 'SSRF', 'XSS',
        'SQL Injection', 'Path Traversal', 'Information Disclosure', ''
    ]

    @staticmethod
    def validate_threat_id(threat_id: str) -> Tuple[bool, str]:
        """CVE ID 형식 검증해요"""
        if not threat_id or threat_id == "":
            return False, "threat_id는 필수 필드입니다"

        # CVE 형식: CVE-YYYY-NNNNN
        if re.match(r'^CVE-\d{4}-\d{4,6}$', threat_id, re.IGNORECASE):
            return True, ""

        # 다른 ID 형식도 허용 (최소 3자 이상)
        if len(threat_id) >= 3 and not any(c in threat_id for c in ['<', '>', '{', '}']):
            return True, ""

        return False, f"유효하지 않은 threat_id 형식: {threat_id}"

    @staticmethod
    def validate_severity(severity: str) -> Tuple[bool, str]:
        """심각도 레벨 검증해요"""
        if severity in DataValidator.VALID_SEVERITIES:
            return True, ""

        return False, f"유효하지 않은 심각도: {severity}. 허용값: {DataValidator.VALID_SEVERITIES}"

    @staticmethod
    def validate_cvss_score(score: float) -> Tuple[bool, str]:
        """CVSS 점수 검증해요"""
        if not isinstance(score, (int, float)):
            return False, f"CVSS 점수는 숫자여야 합니다: {score}"

        if 0.0 <= score <= 10.0:
            return True, ""

        return False, f"CVSS 점수는 0.0~10.0 범위여야 합니다: {score}"

    @staticmethod
    def validate_date(date_str: str) -> Tuple[bool, str]:
        """날짜 형식 검증해요"""
        if not date_str or date_str == "":
            return True, ""  # 선택사항

        # YYYY-MM-DD 형식 검증
        try:
            datetime.strptime(date_str, '%Y-%m-%d')
            return True, ""
        except ValueError:
            return False, f"유효하지 않은 날짜 형식: {date_str}. YYYY-MM-DD 형식 필요"

    @staticmethod
    def validate_confidence_score(score: float) -> Tuple[bool, str]:
        """신뢰도 점수 검증해요"""
        if not isinstance(score, (int, float)):
            return False, f"신뢰도 점수는 숫자여야 합니다: {score}"

        if 0.0 <= score <= 1.0:
            return True, ""

        return False, f"신뢰도 점수는 0.0~1.0 범위여야 합니다: {score}"

    @staticmethod
    def validate_required_fields(data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """필수 필드 검증해요"""
        required_fields = ['threat_id', 'title', 'summary', 'severity', 'cvss_score']
        missing_fields = []

        for field in required_fields:
            if field not in data or data[field] is None or data[field] == "":
                missing_fields.append(field)

        if missing_fields:
            return False, missing_fields

        return True, []

    @staticmethod
    def validate_list_fields(data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """리스트 필드 검증해요"""
        list_fields = ['affected_systems', 'affected_versions', 'affected_components', 'mitigation', 'references']
        errors = []

        for field in list_fields:
            if field in data:
                if not isinstance(data[field], list):
                    errors.append(f"{field}은 리스트여야 합니다: {type(data[field])}")
                elif len(data[field]) > 0:
                    # 리스트의 각 요소가 문자열인지 확인
                    for item in data[field]:
                        if not isinstance(item, str):
                            errors.append(f"{field}의 항목은 문자열이어야 합니다: {item}")

        return len(errors) == 0, errors

    @classmethod
    def validate_full(cls, data: Dict[str, Any]) -> Dict[str, Any]:
        """전체 데이터 검증해요"""
        logger.info("🔍 데이터 검증 시작...")

        validation_results = {
            'is_valid': True,
            'errors': [],
            'warnings': [],
            'quality_score': 1.0
        }

        # 1. 필수 필드 검증
        is_valid, missing = cls.validate_required_fields(data)
        if not is_valid:
            validation_results['is_valid'] = False
            validation_results['errors'].extend([f"필수 필드 누락: {field}" for field in missing])
            validation_results['quality_score'] -= 0.3 * len(missing)

        # 2. 각 필드별 검증
        # threat_id
        is_valid, error = cls.validate_threat_id(data.get('threat_id', ''))
        if not is_valid:
            validation_results['errors'].append(error)
            validation_results['quality_score'] -= 0.1

        # severity
        is_valid, error = cls.validate_severity(data.get('severity', ''))
        if not is_valid:
            validation_results['warnings'].append(error)
            validation_results['quality_score'] -= 0.05

        # cvss_score
        is_valid, error = cls.validate_cvss_score(data.get('cvss_score', 0))
        if not is_valid:
            validation_results['warnings'].append(error)
            validation_results['quality_score'] -= 0.05

        # publish_date
        if data.get('publish_date'):
            is_valid, error = cls.validate_date(data.get('publish_date', ''))
            if not is_valid:
                validation_results['warnings'].append(error)
                validation_results['quality_score'] -= 0.05

        # confidence_score
        is_valid, error = cls.validate_confidence_score(data.get('confidence_score', 0))
        if not is_valid:
            validation_results['errors'].append(error)
            validation_results['quality_score'] -= 0.1

        # 3. 리스트 필드 검증
        is_valid, list_errors = cls.validate_list_fields(data)
        if not is_valid:
            validation_results['warnings'].extend(list_errors)
            validation_results['quality_score'] -= 0.05 * len(list_errors)

        # 품질 점수 범위 조정
        validation_results['quality_score'] = max(0.0, min(1.0, validation_results['quality_score']))

        # 로깅
        if validation_results['is_valid']:
            logger.info(f"✅ 검증 완료: 모든 필드 유효 (품질 점수: {validation_results['quality_score']:.2f})")
        else:
            logger.error(f"❌ 검증 실패: {len(validation_results['errors'])}개 에러")
            for error in validation_results['errors'][:3]:
                logger.error(f"   - {error}")

        return validation_results
