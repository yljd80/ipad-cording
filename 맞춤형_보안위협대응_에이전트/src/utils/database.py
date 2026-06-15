import uuid
from datetime import datetime
from zoneinfo import ZoneInfo
from contextlib import contextmanager

# Korea/Seoul 시간대
SEOUL_TZ = ZoneInfo("Asia/Seoul")
from sqlalchemy import create_engine, Column, String, DateTime, Boolean, Integer, JSON, ForeignKey, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from config.settings import DATABASE_URL

# SQLAlchemy 설정해요
if "sqlite" in DATABASE_URL:
    # SQLite: busy_timeout 추가 (동시성 문제 해결)
    engine = create_engine(
        DATABASE_URL,
        connect_args={
            "check_same_thread": False,
            "timeout": 30  # 30초 동안 재시도
        },
        pool_pre_ping=True,  # 연결 상태 확인
        pool_size=1,  # SQLite는 1개 연결만 사용
        max_overflow=0  # 추가 연결 생성 금지
    )
else:
    engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ============ 데이터베이스 모델 정의 ============

class FeedConfiguration(Base):
    """피드 설정 정보 테이블"""

    __tablename__ = "feed_configurations"

    # Primary Key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # 기본 정보
    feed_name = Column(String(255), nullable=False, index=True)
    feed_url = Column(String(2048), nullable=False)
    collection_method = Column(String(50), nullable=False)  # "API" 또는 "CRAWLING"
    api_key_encrypted = Column(Text, nullable=True)  # 암호화된 API Key

    # 활성화 상태
    is_active = Column(Boolean, default=True, index=True)

    # 스케줄링 설정
    schedule_expression = Column(String(255), nullable=False)  # cron 표현식 (예: "0 9,12,14 * * *")
    initial_collection_days = Column(Integer, default=90)  # 초기 수집 기간

    # 통합 가이드
    integration_guide_url = Column(String(2048), nullable=True)  # API 연동 가이드 URL/경로

    # 메타데이터
    last_collected_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(SEOUL_TZ))
    updated_at = Column(DateTime, default=lambda: datetime.now(SEOUL_TZ), onupdate=lambda: datetime.now(SEOUL_TZ))

    # 관계 정의
    collected_data = relationship("CollectedData", back_populates="feed", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<FeedConfiguration(id='{self.id}', feed_name='{self.feed_name}', is_active={self.is_active})>"


class CollectedData(Base):
    """수집된 위협 정보 데이터 테이블 (전처리 전 원본)"""

    __tablename__ = "collected_data"

    # Primary Key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Foreign Key
    feed_id = Column(String(36), ForeignKey("feed_configurations.id"), nullable=False, index=True)

    # 원본 데이터 (JSON 형식, 전처리 전)
    raw_json_data = Column(JSON, nullable=False)

    # 메타데이터
    collection_timestamp = Column(DateTime, default=lambda: datetime.now(SEOUL_TZ), index=True)
    data_source_url = Column(String(2048), nullable=True)  # 데이터의 출처 URL
    status = Column(String(50), default="raw")  # "raw" (원본), "stored" (저장됨)

    # 관계 정의
    feed = relationship("FeedConfiguration", back_populates="collected_data")

    def __repr__(self):
        return f"<CollectedData(id='{self.id}', feed_id='{self.feed_id}', collection_timestamp={self.collection_timestamp})>"


class ProcessedData(Base):
    """전처리된 위협 정보 데이터 테이블 (구조화된 추출 데이터)"""

    __tablename__ = "processed_data"

    # Primary Key
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Foreign Key
    feed_id = Column(String(36), ForeignKey("feed_configurations.id"), nullable=False, index=True)
    collected_data_id = Column(String(36), nullable=True)  # 원본 데이터 참조

    # 위협 정보 - 기본
    threat_id = Column(String(255), nullable=False, index=True)  # CVE-2024-1234
    title = Column(String(500), nullable=False, index=True)
    summary = Column(Text, nullable=False)

    # 위협 정보 - 영향 범위
    affected_systems = Column(JSON, default=[])  # List[str]
    affected_versions = Column(JSON, default=[])  # List[str]
    affected_components = Column(JSON, default=[])  # List[str]

    # 위협 정보 - 심각도
    severity = Column(String(50), nullable=False, index=True)  # Critical, High, Medium, Low
    cvss_score = Column(Integer, default=0, index=True)  # 0~10 (정수로 저장)

    # 위협 정보 - 공격
    attack_vector = Column(String(100), nullable=True)  # Network, Local, etc
    attack_type = Column(String(100), nullable=True)  # RCE, Privilege Escalation, etc

    # 위협 정보 - 대응
    mitigation = Column(JSON, default=[])  # List[str]
    patch_available = Column(Boolean, default=False, index=True)
    patch_version = Column(String(255), nullable=True)

    # 위협 정보 - 추가
    publish_date = Column(String(10), nullable=True, index=True)  # YYYY-MM-DD
    references = Column(JSON, default=[])  # List[str]

    # 품질 지표
    confidence_score = Column(Integer, default=0)  # 0~100 (정수)
    quality_score = Column(Integer, default=0)  # 0~100 (정수)
    processing_status = Column(String(50), default="success")  # success, needs_review, failed

    # 메타데이터
    processed_timestamp = Column(DateTime, default=lambda: datetime.now(SEOUL_TZ), index=True)
    source_url = Column(String(2048), nullable=True)

    # 관계 정의
    feed = relationship("FeedConfiguration")

    def __repr__(self):
        return f"<ProcessedData(id='{self.id}', threat_id='{self.threat_id}', severity='{self.severity}')>"


# ============ 데이터베이스 초기화 ============

def init_db():
    """모든 테이블을 생성해요"""
    from src.utils.logger import logger
    Base.metadata.create_all(bind=engine)
    logger.info("✅ 데이터베이스 테이블이 생성되었어요")


# ============ 세션 관리 ============

@contextmanager
def get_session():
    """컨텍스트 매니저로 DB 세션을 관리해요

    사용법:
        with get_session() as session:
            feeds = session.query(FeedConfiguration).all()
    """
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def get_feed_by_id(feed_id: str):
    """특정 피드 설정을 조회해요"""
    with get_session() as session:
        return session.query(FeedConfiguration).filter(
            FeedConfiguration.id == feed_id
        ).first()


def get_all_active_feeds():
    """모든 활성화된 피드를 조회해요"""
    with get_session() as session:
        return session.query(FeedConfiguration).filter(
            FeedConfiguration.is_active == True
        ).all()


def save_collected_data(feed_id: str, raw_data: list, source_url: str = None) -> str:
    """수집된 데이터를 DB에 저장해요 (재시도 로직 포함)

    Args:
        feed_id: 피드 ID
        raw_data: 수집된 원본 데이터 (리스트)
        source_url: 데이터의 출처 URL (선택사항)

    Returns:
        저장된 데이터의 ID
    """
    import time

    max_retries = 3
    for attempt in range(max_retries):
        session = SessionLocal()
        try:
            collected = CollectedData(
                feed_id=feed_id,
                raw_json_data=raw_data,
                data_source_url=source_url,
                collection_timestamp=datetime.now(SEOUL_TZ)
            )
            session.add(collected)
            session.commit()
            logger.info(f"✅ 데이터 저장 성공: {len(raw_data)}개 항목")
            return collected.id
        except Exception as e:
            session.rollback()
            if attempt < max_retries - 1:
                # 재시도 (대기 시간 증가)
                wait_time = 1 * (attempt + 1)
                logger.warning(f"⚠️ 데이터 저장 재시도 ({attempt + 1}/{max_retries}): {wait_time}초 대기 - {str(e)}")
                time.sleep(wait_time)
            else:
                logger.error(f"❌ 데이터 저장 최종 실패: {str(e)}")
                raise
        finally:
            session.close()


def update_feed_collection_time(feed_id: str):
    """피드의 마지막 수집 시간을 업데이트해요"""
    session = SessionLocal()
    try:
        feed = session.query(FeedConfiguration).filter(
            FeedConfiguration.id == feed_id
        ).first()

        if feed:
            feed.last_collected_at = datetime.now(SEOUL_TZ)
            session.commit()
    finally:
        session.close()
