"""3단계: 지시 및 추론 (Prompting & Reasoning)

Few-shot Prompting과 Chain-of-Thought 기법을 활용한 LLM 기반 데이터 추출해요.
"""

from typing import Dict, Any, List
from src.agents.base_agent import BaseAgent
from src.preprocessor.schema_extractor import ThreatInformationSchema, SchemaExtractor
from src.utils.logger import logger
import json


class DataExtractor:
    """LLM을 활용한 위협 정보 추출"""

    def __init__(self):
        self.agent = BaseAgent()
        self.schema_extractor = SchemaExtractor()

        # Few-shot 예시 (정확도 개선)
        self.few_shot_examples = [
            {
                "input": "Apache Log4j Remote Code Execution Vulnerability. Critical CVSS 10.0. "
                         "Affects versions 2.0 to 2.17.0. Update to 2.17.1 or later.",
                "output": {
                    "threat_id": "CVE-2021-44228",
                    "title": "Apache Log4j Remote Code Execution",
                    "summary": "Critical RCE vulnerability in Apache Log4j via JNDI injection",
                    "affected_systems": ["Apache Log4j"],
                    "affected_versions": ["2.0~2.17.0"],
                    "affected_components": ["log4j-core"],
                    "severity": "Critical",
                    "cvss_score": 10.0,
                    "attack_vector": "Network",
                    "attack_type": "RCE",
                    "mitigation": ["Upgrade to 2.17.1 or later"],
                    "patch_available": True,
                    "patch_version": "2.17.1",
                    "confidence_score": 0.95
                }
            },
            {
                "input": "Windows Server Remote Desktop Protocol Vulnerability discovered. "
                         "CVSS 8.8. Affects Windows Server 2016, 2019, 2022. "
                         "Mitigation: Apply KB5014668 patch.",
                "output": {
                    "threat_id": "CVE-2023-21889",
                    "title": "Windows Remote Desktop Protocol Vulnerability",
                    "summary": "High severity vulnerability in RDP allowing unauthorized access",
                    "affected_systems": ["Windows Server 2016", "Windows Server 2019", "Windows Server 2022"],
                    "affected_versions": ["All versions"],
                    "severity": "High",
                    "cvss_score": 8.8,
                    "attack_vector": "Network",
                    "attack_type": "Privilege Escalation",
                    "mitigation": ["Apply KB5014668 patch", "Restrict RDP access"],
                    "patch_available": True,
                    "patch_version": "KB5014668",
                    "confidence_score": 0.92
                }
            }
        ]

    def _build_cot_prompt(self, text: str) -> str:
        """Chain-of-Thought 프롬프트 구성해요"""

        schema = self.schema_extractor.get_schema_template()

        few_shot_section = "### Few-shot 예시:\n\n"
        for i, example in enumerate(self.few_shot_examples, 1):
            few_shot_section += f"예시 {i}:\n입력: {example['input']}\n출력: {json.dumps(example['output'], ensure_ascii=False, indent=2)}\n\n"

        prompt = f"""당신은 위협 정보 추출 전문가예요.

아래 위협 정보 텍스트에서 구조화된 위협 정보를 추출해주세요.

[추출 스키마]
{json.dumps(schema['schema'], ensure_ascii=False, indent=2)}

[Few-shot 예시]
{few_shot_section}

[Chain-of-Thought 추출 단계]
1. 먼저 텍스트의 전체 주제를 파악해요 (어떤 위협인가?)
2. threat_id, severity, CVSS 점수 같은 핵심 정보를 찾아요
3. 영향받는 시스템과 버전을 정리해요 (본문에 명시된 모든 것)
4. 공격 벡터(Network/Local/Adjacent/Physical)와 공격 유형(RCE/Privilege Escalation 등)을 분류해요
5. 대응 방법, 패치 정보, 참고 링크를 추출해요
6. 각 항목의 신뢰도를 평가해요 (confidence_score)

[추출할 위협 정보]
{text[:2000]}

[출력 규칙]
1. 반드시 JSON 형식으로 출력해요
2. 필수 필드: threat_id, title, summary, severity, cvss_score
3. 정보가 없는 필드는 기본값 사용 (빈 리스트, 0, "", "Unknown")
4. confidence_score는 0.0~1.0 범위에서 추출 확실성 평가
5. 날짜는 YYYY-MM-DD 형식 유지

이제 JSON 형식의 구조화된 데이터를 출력해주세요:"""

        return prompt

    async def extract(self, text: str, source_url: str = "") -> Dict[str, Any]:
        """위협 정보를 추출해요

        Args:
            text: 추출할 텍스트
            source_url: 출처 URL (선택사항)

        Returns:
            추출된 위협 정보
        """
        logger.info("🔄 LLM 기반 데이터 추출 시작...")

        try:
            # 1. 추출 필드 식별
            field_analysis = self.schema_extractor.extract_schema_fields(text)

            # 2. Chain-of-Thought 프롬프트 구성
            prompt = self._build_cot_prompt(text)

            # 3. LLM 호출
            logger.info("📞 LLM 호출 중 (Few-shot + CoT)...")
            response = self.agent.call_llm(
                prompt,
                temperature=0.2,  # 낮은 온도로 일관성 높임
                max_tokens=2048
            )

            # 4. JSON 파싱
            logger.info("📦 응답 파싱 중...")

            # Markdown 코드 블록 제거
            import re
            json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
            else:
                json_str = response

            # JSON 파싱
            extracted_data = json.loads(json_str)

            # 스키마 검증
            threat_info = ThreatInformationSchema(**extracted_data)

            logger.info(f"✅ 추출 완료: {threat_info.threat_id} ({threat_info.severity})")

            return {
                'status': 'success',
                'data': threat_info.model_dump(),
                'source_url': source_url,
                'field_coverage': field_analysis['coverage_rate'],
                'confidence_score': threat_info.confidence_score,
                'raw_response': response
            }

        except json.JSONDecodeError as e:
            logger.error(f"❌ JSON 파싱 실패: {str(e)}")
            return {
                'status': 'json_error',
                'error': str(e),
                'raw_response': response if 'response' in locals() else ""
            }

        except Exception as e:
            logger.error(f"❌ 추출 실패: {str(e)}")
            return {
                'status': 'error',
                'error': str(e)
            }
