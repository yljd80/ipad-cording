"""Collector Registry: 동적으로 생성된 모든 Collector를 관리해요

생성된 Collector 인스턴스를 레지스트리에 등록/조회/제거하여
런타임에 동적으로 관리할 수 있어요.
"""

from src.utils.logger import logger

# Collector 레지스트리 (feed_id -> Collector 인스턴스)
_collector_registry = {}


def register_collector(feed_id: str, collector_instance) -> None:
    """생성된 Collector 인스턴스를 레지스트리에 등록해요

    Args:
        feed_id: 피드 고유 ID
        collector_instance: Collector 인스턴스
    """
    _collector_registry[feed_id] = collector_instance
    logger.info(f"✅ Collector 등록: {feed_id} ({collector_instance.__class__.__name__})")


def get_collector(feed_id: str):
    """등록된 Collector 인스턴스를 조회해요

    Args:
        feed_id: 피드 고유 ID

    Returns:
        Collector 인스턴스 또는 None (미등록 시)
    """
    if feed_id in _collector_registry:
        return _collector_registry[feed_id]
    logger.warning(f"⚠️ 등록되지 않은 Collector: {feed_id}")
    return None


def unregister_collector(feed_id: str) -> None:
    """Collector를 레지스트리에서 제거해요

    Args:
        feed_id: 피드 고유 ID
    """
    if feed_id in _collector_registry:
        del _collector_registry[feed_id]
        logger.info(f"🗑️ Collector 제거: {feed_id}")
    else:
        logger.warning(f"⚠️ 제거할 Collector가 없어요: {feed_id}")


def get_all_collectors() -> dict:
    """모든 등록된 Collector를 조회해요

    Returns:
        {feed_id: Collector 인스턴스} 딕셔너리
    """
    return _collector_registry.copy()


def clear_all_collectors() -> None:
    """모든 Collector를 제거해요 (재시작 시)"""
    _collector_registry.clear()
    logger.info("🧹 모든 Collector가 제거되었어요")
