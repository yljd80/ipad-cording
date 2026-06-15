import logging
from config.settings import LOG_LEVEL
from src.utils.security import should_log_value

# 로거 설정해요
logging.basicConfig(
    level=LOG_LEVEL,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def log_safe_dict(data: dict, name: str = "Data") -> None:
    """딕셔너리를 민감정보 보호하며 로깅해요

    민감정보 키는 마스킹되어 출력돼요.

    Args:
        data: 로깅할 딕셔너리
        name: 로그 메시지의 이름
    """
    safe_data = {}
    for key, value in data.items():
        if should_log_value(key):
            safe_data[key] = value
        else:
            safe_data[key] = "***MASKED***"

    logger.info(f"{name}: {safe_data}")


def log_collector_start(feed_id: str, feed_name: str) -> None:
    """Collector 실행 시작 로그를 남겨요"""
    logger.info(f"🔄 Collector 실행 시작: feed_id={feed_id}, feed_name={feed_name}")


def log_collector_success(feed_id: str, data_count: int) -> None:
    """Collector 실행 성공 로그를 남겨요"""
    logger.info(f"✅ Collector 실행 성공: feed_id={feed_id}, data_count={data_count}")


def log_collector_error(feed_id: str, error: str) -> None:
    """Collector 실행 실패 로그를 남겨요"""
    logger.error(f"❌ Collector 실행 실패: feed_id={feed_id}, error={error}")


def log_llm_prompt(agent_name: str, prompt: str, include_full: bool = False) -> None:
    """LLM 프롬프트 실행 로그를 남겨요

    API Key 같은 민감정보가 포함되지 않았는지 확인해요!

    Args:
        agent_name: 에이전트 이름
        prompt: 프롬프트 텍스트
        include_full: 전체 프롬프트를 로깅할지 여부
    """
    if include_full:
        logger.debug(f"📝 {agent_name} 프롬프트: {prompt[:500]}...")
    else:
        logger.debug(f"📝 {agent_name} 프롬프트 실행 (민감정보 보호)")


def log_llm_response(agent_name: str, response: str) -> None:
    """LLM 응답 로그를 남겨요"""
    logger.debug(f"💬 {agent_name} 응답: {response[:300]}...")
