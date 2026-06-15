import os
from openai import OpenAI
from config.settings import OPENAI_API_KEY, LLM_MODEL
from src.utils.logger import logger, log_llm_prompt, log_llm_response


class BaseAgent:
    """LLM 기반 에이전트 기본 클래스 (OpenAI gpt-4o-mini 사용)"""

    def __init__(self, model: str = LLM_MODEL):
        """에이전트를 초기화해요

        Args:
            model: 사용할 LLM 모델 (기본값: gpt-4o-mini)

        주의: OPENAI_API_KEY는 .env 파일에서만 로드돼요!
        """
        if not OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY 환경변수가 설정되어 있지 않아요")

        self.client = OpenAI(api_key=OPENAI_API_KEY)
        self.model = model
        logger.info(f"✅ {self.__class__.__name__} 에이전트가 초기화되었어요 (모델: {model})")

    def call_llm(self, prompt: str, temperature: float = 0.7, max_tokens: int = 4096) -> str:
        """LLM을 호출해요

        Args:
            prompt: 프롬프트 텍스트
            temperature: 응답의 창의성 (0.0~2.0, 기본값 0.7)
            max_tokens: 최대 토큰 수 (기본값 4096)

        Returns:
            LLM의 응답 텍스트

        주의: 프롬프트에 API Key나 민감정보를 절대 포함하지 마세요!
        """
        try:
            # 프롬프트 로깅 (민감정보 제외)
            log_llm_prompt(self.__class__.__name__, prompt, include_full=False)

            # LLM 호출
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature,
                max_tokens=max_tokens,
            )

            # 응답 로깅
            result = response.choices[0].message.content
            log_llm_response(self.__class__.__name__, result)

            # 토큰 사용량 로깅 (민감정보 아님)
            self._log_token_usage(response)

            return result

        except Exception as e:
            logger.error(f"❌ LLM 호출 실패: {str(e)}")
            raise

    def call_llm_with_tools(self, prompt: str, tools: list, temperature: float = 0.7) -> dict:
        """도구(Tool)를 사용하여 LLM을 호출해요

        Args:
            prompt: 프롬프트 텍스트
            tools: OpenAI Tool 스키마 리스트
            temperature: 응답의 창의성

        Returns:
            LLM의 응답 (도구 호출 포함)

        주의: 이 메서드는 나중에 필요할 때 확장해요
        """
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                tools=tools,
                temperature=temperature,
            )

            self._log_token_usage(response)
            return response

        except Exception as e:
            logger.error(f"❌ Tool 사용 LLM 호출 실패: {str(e)}")
            raise

    def _log_token_usage(self, response) -> None:
        """토큰 사용량을 로깅해요 (API Key나 민감정보는 포함하지 않음)

        Args:
            response: OpenAI API 응답 객체
        """
        if hasattr(response, 'usage'):
            usage = response.usage
            logger.debug(
                f"📊 토큰 사용량: "
                f"입력={usage.prompt_tokens}, "
                f"출력={usage.completion_tokens}, "
                f"총합={usage.total_tokens}"
            )
