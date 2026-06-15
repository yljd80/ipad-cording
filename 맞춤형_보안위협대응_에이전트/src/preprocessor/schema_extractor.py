"""2단계: 추출 스키마 정의 (Schema Definition)

위협 정보 추출을 위한 JSON 스키마 정의 및 정보 자산 매칭해요.
"""

from typing import Dict, List, Any
from pydantic import BaseModel, Field
from src.utils.logger import logger


# 추출할 위협 정보 스키마
class ThreatInformationSchema(BaseModel):
    """위협 정보 추출 스키마"""

    # 기본 정보
    threat_id: str = Field(..., description="CVE, 취약점 ID 등의 고유 식별자")
    title: str = Field(..., description="위협/취약점의 제목")
    summary: str = Field(..., description="주요 내용 요약 (3-5문장)")

    # 영향받는 자산 (정보 자산 매칭)
    affected_systems: List[str] = Field(
        default_factory=list,
        description="영향받는 OS, 애플리케이션, 시스템 명칭"
    )
    affected_versions: List[str] = Field(
        default_factory=list,
        description="영향받는 버전 (예: 7.0~7.5, 8.0 이상 등)"
    )
    affected_components: List[str] = Field(
        default_factory=list,
        description="영향받는 오픈소스 또는 컴포넌트"
    )

    # 위험도 정보
    severity: str = Field(
        default="Unknown",
        description="심각도 레벨 (Critical, High, Medium, Low, Unknown)"
    )
    cvss_score: float = Field(
        default=0.0,
        description="CVSS 점수 (0.0~10.0)"
    )

    # 공격 정보
    attack_vector: str = Field(
        default="",
        description="공격 벡터 (Network, Adjacent, Local, Physical)"
    )
    attack_type: str = Field(
        default="",
        description="공격 유형 (RCE, Privilege Escalation, DoS 등)"
    )

    # 대응 방안
    mitigation: List[str] = Field(
        default_factory=list,
        description="대응 방법/완화 방안"
    )
    patch_available: bool = Field(
        default=False,
        description="패치 가용 여부"
    )
    patch_version: str = Field(
        default="",
        description="패치 버전 정보"
    )

    # 추가 정보
    publish_date: str = Field(
        default="",
        description="공개 날짜 (YYYY-MM-DD 형식)"
    )
    references: List[str] = Field(
        default_factory=list,
        description="참고 링크 (최대 5개)"
    )

    # 신뢰도
    confidence_score: float = Field(
        default=0.0,
        description="LLM 추출 신뢰도 점수 (0.0~1.0)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "threat_id": "CVE-2024-1234",
                "title": "Apache Log4j 원격 코드 실행 취약점",
                "summary": "Apache Log4j의 JNDI 주입 취약점으로 인한 RCE 공격 가능",
                "affected_systems": ["Apache Log4j"],
                "affected_versions": ["2.0~2.17.0"],
                "affected_components": ["log4j-core"],
                "severity": "Critical",
                "cvss_score": 10.0,
                "attack_vector": "Network",
                "attack_type": "RCE",
                "mitigation": ["Log4j를 2.17.1 이상으로 업그레이드", "Workaround 적용"],
                "patch_available": True,
                "patch_version": "2.17.1",
                "publish_date": "2024-01-15",
                "references": ["https://nvd.nist.gov/vuln/detail/CVE-2024-1234"],
                "confidence_score": 0.95
            }
        }


class SchemaExtractor:
    """추출 스키마 정의 및 정보 자산 매칭"""

    # 정보 자산 키워드 (우리 조직의 주요 자산)
    ASSET_KEYWORDS = {
        'operating_systems': [
            'windows', 'linux', 'ubuntu', 'rhel', 'centos',
            'debian', 'macos', 'ios', 'android', 'freebsd'
        ],
        'applications': [
            'apache', 'nginx', 'docker', 'kubernetes', 'jenkins',
            'jira', 'confluence', 'gitlab', 'github', 'slack',
            'microsoft exchange', 'aws', 'azure', 'gcp'
        ],
        'databases': [
            'mysql', 'postgresql', 'mongodb', 'redis', 'elasticsearch',
            'oracle', 'sqlserver', 'mariadb', 'cassandra'
        ],
        'open_source': [
            'log4j', 'openssl', 'java', 'python', 'node.js',
            'react', 'angular', 'vue', 'spring', 'django',
            'fastapi', 'express'
        ],
    }

    SEVERITY_LEVELS = {
        'critical': ['critical', 'critical severity', '9.0~10.0'],
        'high': ['high', 'high severity', '7.0~8.9'],
        'medium': ['medium', 'medium severity', '4.0~6.9'],
        'low': ['low', 'low severity', '0.1~3.9'],
    }

    @staticmethod
    def extract_schema_fields(threat_text: str) -> Dict[str, Any]:
        """위협 정보 텍스트에서 추출할 필드 식별해요"""
        logger.info("🔍 추출 필드 식별 중...")

        # 스키마 필드와 해당 키워드 매핑
        field_keywords = {
            'threat_id': [
                'cve-', 'cve ', 'vulnerability id', '취약점 번호',
                'vuln-id', 'advisory'
            ],
            'affected_systems': [
                'affects', 'affected', 'vulnerable version',
                '영향받는', '대상'
            ],
            'severity': [
                'severity', 'critical', 'high', 'medium', 'low',
                '심각도'
            ],
            'attack_vector': [
                'attack vector', 'cvss', '공격 방식',
                'network', 'local', 'adjacent'
            ],
            'mitigation': [
                'mitigation', 'workaround', 'fix', 'patch',
                '대응', '해결', '패치'
            ],
        }

        identified_fields = []
        text_lower = threat_text.lower()

        for field, keywords in field_keywords.items():
            for keyword in keywords:
                if keyword in text_lower:
                    identified_fields.append(field)
                    break

        logger.info(f"✅ 식별된 필드: {identified_fields}")
        return {
            'identified_fields': identified_fields,
            'total_fields': len(ThreatInformationSchema.model_fields),
            'coverage_rate': len(identified_fields) / len(ThreatInformationSchema.model_fields)
        }

    @staticmethod
    def match_asset_keywords(text: str) -> Dict[str, List[str]]:
        """정보 자산 키워드 매칭해요"""
        logger.info("🏢 정보 자산 키워드 매칭 중...")

        matched_assets = {
            'operating_systems': [],
            'applications': [],
            'databases': [],
            'open_source': []
        }

        text_lower = text.lower()

        for asset_type, keywords in SchemaExtractor.ASSET_KEYWORDS.items():
            for keyword in keywords:
                if keyword in text_lower:
                    matched_assets[asset_type].append(keyword.title())

        # 중복 제거
        for asset_type in matched_assets:
            matched_assets[asset_type] = list(set(matched_assets[asset_type]))

        total_matched = sum(len(v) for v in matched_assets.values())
        logger.info(f"✅ 매칭된 자산: {total_matched}개 ({matched_assets})")

        return matched_assets

    @staticmethod
    def get_schema_template() -> Dict[str, Any]:
        """스키마 템플릿 반환해요"""
        return {
            'schema': ThreatInformationSchema.model_json_schema(),
            'example': ThreatInformationSchema.model_config.get('json_schema_extra', {}).get('example', {})
        }
