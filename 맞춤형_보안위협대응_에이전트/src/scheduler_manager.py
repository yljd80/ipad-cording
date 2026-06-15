import asyncio
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from src.utils.logger import logger


class SchedulerManager:
    """피드 기반 동적 스케줄 관리자

    APScheduler를 사용하여 피드의 스케줄을 동적으로
    추가/수정/제거해요.
    """

    def __init__(self):
        """스케줄러 매니저를 초기화해요"""
        self.scheduler = BackgroundScheduler()
        self.feed_jobs = {}  # feed_id -> job_id 매핑
        logger.info("✅ SchedulerManager 초기화됨")

    def start(self) -> None:
        """스케줄러를 시작해요"""
        if not self.scheduler.running:
            self.scheduler.start()
            logger.info("🚀 스케줄러 시작됨")
        else:
            logger.warning("⚠️ 스케줄러가 이미 실행 중이어요")

    def shutdown(self) -> None:
        """스케줄러를 종료해요"""
        if self.scheduler.running:
            self.scheduler.shutdown()
            logger.info("⏹️ 스케줄러 종료됨")

    async def register_feed_schedule(
        self,
        feed_id: str,
        feed_config: dict,
        collection_func=None
    ) -> None:
        """새 피드의 스케줄을 등록해요

        Args:
            feed_id: 피드 고유 ID
            feed_config: 피드 설정 정보
                - schedule_expression: cron 표현식 (예: "0 9,12,14 * * *")
            collection_func: 수집 함수 (기본값: _default_collect_job)

        Cron 표현식 예시:
            - "0 9,12,14 * * *" = 매일 9시, 12시, 14시에 실행
            - "0 */4 * * *" = 4시간마다 실행
            - "0 7 * * *" = 매일 7시에 실행
        """

        feed_name = feed_config.get('feed_name', feed_id)
        cron_expr = feed_config.get('schedule_expression')

        if not cron_expr:
            logger.warning(f"⚠️ 스케줄 표현식이 없어요: {feed_id}")
            return

        try:
            # 기존 스케줄 제거
            if feed_id in self.feed_jobs:
                self.remove_feed_schedule(feed_id)

            # 스케줄 등록
            if collection_func is None:
                collection_func = self._default_collect_job

            job = self.scheduler.add_job(
                collection_func,
                CronTrigger.from_crontab(cron_expr),
                args=[feed_id, feed_config],
                id=f"feed_{feed_id}",
                name=f"수집: {feed_name}"
            )

            self.feed_jobs[feed_id] = job.id
            logger.info(
                f"📅 스케줄 등록: {feed_name} (cron: {cron_expr}, job_id: {job.id})"
            )

        except Exception as e:
            logger.error(f"❌ 스케줄 등록 실패 ({feed_name}): {str(e)}")
            raise

    def remove_feed_schedule(self, feed_id: str) -> None:
        """피드의 스케줄을 제거해요

        Args:
            feed_id: 피드 고유 ID
        """
        if feed_id in self.feed_jobs:
            try:
                job_id = self.feed_jobs[feed_id]
                self.scheduler.remove_job(job_id)
                del self.feed_jobs[feed_id]
                logger.info(f"🗑️ 스케줄 제거: {feed_id}")
            except Exception as e:
                logger.error(f"❌ 스케줄 제거 실패 ({feed_id}): {str(e)}")
        else:
            logger.warning(f"⚠️ 제거할 스케줄이 없어요: {feed_id}")

    async def update_feed_schedule(
        self,
        feed_id: str,
        feed_config: dict
    ) -> None:
        """피드의 스케줄을 업데이트해요

        Args:
            feed_id: 피드 고유 ID
            feed_config: 업데이트된 피드 설정
        """
        logger.info(f"🔄 스케줄 업데이트: {feed_id}")

        try:
            # 기존 스케줄 제거
            self.remove_feed_schedule(feed_id)

            # 새 스케줄 등록
            await self.register_feed_schedule(feed_id, feed_config)

            logger.info(f"✅ 스케줄 업데이트 완료: {feed_id}")

        except Exception as e:
            logger.error(f"❌ 스케줄 업데이트 실패: {str(e)}")
            raise

    def get_all_jobs(self) -> list:
        """모든 등록된 작업을 조회해요

        Returns:
            작업 리스트
        """
        return self.scheduler.get_jobs()

    def get_feed_jobs(self) -> dict:
        """모든 피드 작업 매핑을 조회해요

        Returns:
            {feed_id: job_id} 딕셔너리
        """
        return self.feed_jobs.copy()

    async def _default_collect_job(self, feed_id: str, feed_config: dict) -> None:
        """기본 수집 작업 (실제 구현은 main.py에서 오버라이드)

        Args:
            feed_id: 피드 ID
            feed_config: 피드 설정
        """
        logger.info(f"📥 기본 수집 작업 실행: {feed_id}")
        # 실제 구현은 main.py에서 수행해요
        pass

    def pause_feed_schedule(self, feed_id: str) -> None:
        """피드의 스케줄을 일시 중지해요

        Args:
            feed_id: 피드 고유 ID
        """
        if feed_id in self.feed_jobs:
            try:
                job_id = self.feed_jobs[feed_id]
                job = self.scheduler.get_job(job_id)
                if job:
                    job.pause()
                    logger.info(f"⏸️ 스케줄 일시 중지: {feed_id}")
            except Exception as e:
                logger.error(f"❌ 스케줄 일시 중지 실패 ({feed_id}): {str(e)}")

    def resume_feed_schedule(self, feed_id: str) -> None:
        """일시 중지된 피드의 스케줄을 재개해요

        Args:
            feed_id: 피드 고유 ID
        """
        if feed_id in self.feed_jobs:
            try:
                job_id = self.feed_jobs[feed_id]
                job = self.scheduler.get_job(job_id)
                if job:
                    job.resume()
                    logger.info(f"▶️ 스케줄 재개: {feed_id}")
            except Exception as e:
                logger.error(f"❌ 스케줄 재개 실패 ({feed_id}): {str(e)}")
