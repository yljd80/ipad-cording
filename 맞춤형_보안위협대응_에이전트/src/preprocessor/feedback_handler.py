"""5단계: 예외 처리 및 피드백 루프 (Error Handling & Feedback)

재시도 로직, 신뢰도 평가, 인간 개입(Human-in-the-Loop) 처리해요.
"""

from typing import Dict, Any, List
from src.agents.base_agent import BaseAgent
from src.preprocessor.validator import DataValidator
from src.utils.logger import logger
import json


class FeedbackHandler:
    """피드백 루프 및 재시도 로직"""

    # 신뢰도 임계값
    CONFIDENCE_THRESHOLD = 0.7
    MAX_RETRIES = 3

    def __init__(self):
        self.agent = BaseAgent()
        self.validator = DataValidator()

    async def handle_validation_error(
        self,
        text: str,
        extracted_data: Dict[str, Any],
        validation_result: Dict[str, Any],
        retry_count: int = 0
    ) -> Dict[str, Any]:
        """검증 실패 시 재시도 처리해요

        Args:
            text: 원본 텍스트
            extracted_data: 추출된 데이터
            validation_result: 검증 결과
            retry_count: 현재 재시도 횟수

        Returns:
            재시도 결과
        """
        if retry_count >= self.MAX_RETRIES:
            logger.warning(f"⚠️ 최대 재시도 횟수 도달({self.MAX_RETRIES}), 인간 개입 필요")
            return {
                'status': 'human_review_required',
                'data': extracted_data,
                'errors': validation_result['errors'],
                'reason': '최대 재시도 횟수 초과'
            }

        logger.info(f"🔄 재시도 중 ({retry_count + 1}/{self.MAX_RETRIES})...")

        # 에러 메시지 구성
        error_messages = "\n".join([f"- {error}" for error in validation_result['errors']])

        retry_prompt = f"""이전 추출이 다음과 같은 오류가 있었어요:

{error_messages}

다음 텍스트를 다시 분석해서, 위의 오류를 해결하여 정확한 JSON 형식으로 추출해주세요:

"{text[:2000]}"

이전 추출 결과:
{json.dumps(extracted_data, ensure_ascii=False, indent=2)}

특히 다음 항목들을 확인해주세요:
1. 필수 필드가 모두 채워져 있는지
2. CVSS 점수가 0.0~10.0 범위인지
3. 심각도가 유효한 레벨인지 (Critical, High, Medium, Low, Unknown)
4. 날짜 형식이 YYYY-MM-DD인지

이제 정정된 JSON을 ```json 코드 블록으로 출력해주세요:"""

        try:
            response = self.agent.call_llm(
                retry_prompt,
                temperature=0.1,  # 더 낮은 온도로 일관성 높임
                max_tokens=2048
            )

            # JSON 파싱
            import re
            json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
            else:
                json_str = response

            retried_data = json.loads(json_str)

            # 재검증
            retried_validation = self.validator.validate_full(retried_data)

            if retried_validation['is_valid']:
                logger.info(f"✅ 재시도 성공!")
                return {
                    'status': 'success',
                    'data': retried_data,
                    'validation': retried_validation,
                    'retry_count': retry_count + 1
                }
            else:
                # 재귀적으로 다시 재시도
                return await self.handle_validation_error(
                    text,
                    retried_data,
                    retried_validation,
                    retry_count + 1
                )

        except Exception as e:
            logger.error(f"❌ 재시도 중 오류: {str(e)}")
            return {
                'status': 'retry_error',
                'error': str(e),
                'retry_count': retry_count + 1
            }

    async def evaluate_confidence(
        self,
        text: str,
        extracted_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """LLM 신뢰도 평가해요

        Args:
            text: 원본 텍스트
            extracted_data: 추출된 데이터

        Returns:
            신뢰도 평가 결과
        """
        confidence_prompt = f"""다음 텍스트에서 추출한 위협 정보에 대해, 추출의 정확성을 0.0~1.0 사이의 신뢰도로 평가해주세요.

[원본 텍스트]
{text[:2000]}

[추출된 데이터]
{json.dumps(extracted_data, ensure_ascii=False, indent=2)}

평가 기준:
1. CVE ID, 심각도, CVSS 점수가 텍스트와 정확히 일치하는가?
2. 영향받는 시스템과 버전이 명확히 나와있는가?
3. 대응 방법이 충분히 상세한가?
4. 허구적인 정보(환각)가 없는가?

다음 JSON 형식으로 평가 결과를 제공해주세요:
{{
    "confidence_score": 0.85,
    "reasoning": "신뢰도를 결정한 주요 이유",
    "issues": ["문제점1", "문제점2"],
    "recommendations": ["개선사항1", "개선사항2"]
}}

JSON만 출력해주세요:"""

        try:
            response = self.agent.call_llm(confidence_prompt, temperature=0.3, max_tokens=1024)

            import re
            json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
            else:
                json_str = response

            evaluation = json.loads(json_str)

            return {
                'status': 'success',
                'confidence_score': evaluation.get('confidence_score', 0.5),
                'reasoning': evaluation.get('reasoning', ''),
                'issues': evaluation.get('issues', []),
                'recommendations': evaluation.get('recommendations', [])
            }

        except Exception as e:
            logger.warning(f"⚠️ 신뢰도 평가 실패: {str(e)}")
            return {
                'status': 'error',
                'confidence_score': extracted_data.get('confidence_score', 0.5),
                'error': str(e)
            }

    async def human_review_pipeline(
        self,
        threat_id: str,
        extracted_data: Dict[str, Any],
        validation_result: Dict[str, Any],
        confidence_info: Dict[str, Any]
    ) -> Dict[str, Any]:
        """인간 검토 파이프라인 (Human-in-the-Loop)

        Args:
            threat_id: 위협 ID
            extracted_data: 추출된 데이터
            validation_result: 검증 결과
            confidence_info: 신뢰도 정보

        Returns:
            인간 검토 대기 데이터
        """
        logger.warning(f"👤 인간 검토 필요: {threat_id}")

        review_required = (
            confidence_info.get('confidence_score', 0) < self.CONFIDENCE_THRESHOLD or
            not validation_result.get('is_valid', True)
        )

        return {
            'status': 'pending_human_review',
            'threat_id': threat_id,
            'extracted_data': extracted_data,
            'validation_errors': validation_result.get('errors', []),
            'validation_warnings': validation_result.get('warnings', []),
            'quality_score': validation_result.get('quality_score', 0),
            'confidence_score': confidence_info.get('confidence_score', 0),
            'issues': confidence_info.get('issues', []),
            'recommendations': confidence_info.get('recommendations', []),
            'priority': (
                'HIGH' if confidence_info.get('confidence_score', 0) < 0.5 else
                'MEDIUM' if confidence_info.get('confidence_score', 0) < 0.7 else
                'LOW'
            )
        }

    async def process_with_feedback(
        self,
        text: str,
        extracted_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """피드백 루프를 포함한 전체 처리 흐름

        Args:
            text: 원본 텍스트
            extracted_data: 초기 추출 데이터

        Returns:
            최종 처리 결과
        """
        logger.info("🔄 피드백 루프 시작...")

        # 1단계: 검증
        validation_result = self.validator.validate_full(extracted_data)

        if not validation_result['is_valid']:
            # 2단계: 재시도
            retry_result = await self.handle_validation_error(
                text,
                extracted_data,
                validation_result
            )

            if retry_result['status'] != 'success':
                logger.warning(f"⚠️ 검증 실패, 신뢰도 평가 진행...")
                extracted_data = retry_result.get('data', extracted_data)

        # 3단계: 신뢰도 평가
        confidence_info = await self.evaluate_confidence(text, extracted_data)

        # 4단계: 인간 검토 판단
        if (confidence_info.get('confidence_score', 0) < self.CONFIDENCE_THRESHOLD or
            not validation_result['is_valid']):

            logger.warning(f"⚠️ 신뢰도 낮음 또는 검증 실패, 인간 검토 필요")
            return await self.human_review_pipeline(
                extracted_data.get('threat_id', 'Unknown'),
                extracted_data,
                validation_result,
                confidence_info
            )

        logger.info(f"✅ 자동 처리 완료 (신뢰도: {confidence_info.get('confidence_score', 0):.2f})")
        return {
            'status': 'success',
            'data': extracted_data,
            'validation': validation_result,
            'confidence': confidence_info
        }
