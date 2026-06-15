import asyncio
from datetime import datetime
from typing import List, Dict, Any
from src.agents.base_agent import BaseAgent
from src.collectors import get_collector
from src.utils.database import SessionLocal, CollectedData, ProcessedData, update_feed_collection_time
from src.utils.logger import logger
from src.preprocessor import TextPreprocessor, DataExtractor, FeedbackHandler


class CollectionAgent(BaseAgent):
    """위협 정보 수집 실행 Agent

    등록된 Collector를 사용하여 실제 위협 정보를
    수집하고 데이터베이스에 저장해요.
    """

    async def collect_from_feed(self, feed_id: str, feed_config: dict) -> Dict[str, Any]:
        """특정 피드에서 위협 정보를 수집해요

        Args:
            feed_id: 피드 고유 ID
            feed_config: 피드 설정 정보

        Returns:
            수집 결과 딕셔너리:
            {
                'status': 'success' | 'error',
                'feed_id': feed_id,
                'data_count': int,
                'timestamp': datetime,
                'error': str (에러 시)
            }
        """
        feed_name = feed_config.get('feed_name', feed_id)
        logger.info(f"🔄 {feed_name} 수집 시작: feed_id={feed_id}")

        try:
            # 등록된 Collector를 조회해요
            collector = get_collector(feed_id)
            if not collector:
                error_msg = f"Collector가 등록되지 않았어요: {feed_id}"
                logger.error(f"❌ {error_msg}")
                return {
                    'status': 'error',
                    'feed_id': feed_id,
                    'error': error_msg,
                    'timestamp': datetime.utcnow()
                }

            # Collector에서 데이터 수집해요
            logger.info(f"📥 {feed_name} Collector 실행 중...")
            raw_data = await collector.collect()

            # 데이터 검증
            if not isinstance(raw_data, list):
                logger.warning(f"⚠️ 수집된 데이터 타입이 리스트가 아니어요: {type(raw_data)}")
                raw_data = [raw_data] if raw_data else []

            data_count = len(raw_data)
            logger.info(f"📊 수집된 데이터: 총 {data_count}개")

            # DB에 있는 데이터와 비교해서 새로운 데이터만 필터링해요 (중복 제거)
            new_data = await self._filter_duplicate_data(feed_id, raw_data)
            new_data_count = len(new_data)

            logger.info(f"🔍 중복 제거 결과: {new_data_count}개 신규 데이터 (기존 {data_count - new_data_count}개 제외)")

            # 새로운 데이터만 DB에 저장해요
            if new_data_count > 0:
                await self._save_collected_data(feed_id, new_data, feed_config)
                logger.info(f"✅ {feed_name} 수집 완료: {new_data_count}개 신규 데이터 저장됨")

                # 수집된 데이터에 대해 전처리 파이프라인 실행해요
                logger.info(f"🔄 {feed_name} 전처리 파이프라인 시작...")
                await self._preprocess_collected_data(feed_id, new_data, feed_config)
            else:
                logger.warning(f"⚠️ {feed_name} 수집 완료: 신규 데이터 없음 (모두 기존 데이터)")

            # 마지막 수집 시간 업데이트해요
            update_feed_collection_time(feed_id)

            return {
                'status': 'success',
                'feed_id': feed_id,
                'feed_name': feed_name,
                'total_collected': data_count,
                'new_data_count': new_data_count,
                'duplicate_count': data_count - new_data_count,
                'timestamp': datetime.utcnow()
            }

        except asyncio.TimeoutError:
            error_msg = f"{feed_name} 수집 타임아웃 (설정된 시간 초과)"
            logger.error(f"❌ {error_msg}")
            return {
                'status': 'error',
                'feed_id': feed_id,
                'error': error_msg,
                'timestamp': datetime.utcnow()
            }

        except Exception as e:
            error_msg = f"{feed_name} 수집 실패: {str(e)}"
            logger.error(f"❌ {error_msg}")
            return {
                'status': 'error',
                'feed_id': feed_id,
                'error': error_msg,
                'timestamp': datetime.utcnow()
            }

    async def collect_batch(self, feed_configs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """여러 피드를 병렬로 수집해요

        Args:
            feed_configs: 피드 설정 리스트

        Returns:
            각 피드의 수집 결과 리스트
        """
        logger.info(f"🔄 배치 수집 시작: {len(feed_configs)}개 피드")

        # 병렬 수집 작업 생성해요
        tasks = [
            self.collect_from_feed(fc.get('id'), fc)
            for fc in feed_configs
        ]

        # 모든 작업을 병렬로 실행해요
        results = await asyncio.gather(*tasks, return_exceptions=False)

        # 결과 로깅
        success_count = sum(1 for r in results if r.get('status') == 'success')
        error_count = sum(1 for r in results if r.get('status') == 'error')

        logger.info(
            f"✅ 배치 수집 완료: 성공={success_count}, 실패={error_count}"
        )

        return results

    async def _filter_duplicate_data(
        self,
        feed_id: str,
        raw_data: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """DB에 있는 데이터와 비교해서 새로운 데이터만 반환해요 (중복 제거)

        Args:
            feed_id: 피드 ID
            raw_data: 수집된 데이터

        Returns:
            새로운 데이터만 필터링된 리스트
        """
        if not raw_data:
            return []

        session = SessionLocal()
        try:
            # 해당 피드에서 수집된 기존 데이터 조회
            existing_data = session.query(CollectedData).filter(
                CollectedData.feed_id == feed_id
            ).all()

            # 기존 데이터에서 제목, URL, CVE ID 추출
            existing_titles = set()
            existing_urls = set()
            existing_cve_ids = set()

            for item in existing_data:
                try:
                    data = item.raw_json_data
                    if isinstance(data, list):
                        for d in data:
                            # 제목으로 비교
                            if d.get('title'):
                                existing_titles.add(d.get('title').strip().lower())
                            # URL로 비교
                            if d.get('url'):
                                existing_urls.add(d.get('url').strip().lower())
                            # CVE ID로 비교
                            if d.get('cve_id'):
                                existing_cve_ids.add(d.get('cve_id').strip().upper())
                except Exception as e:
                    logger.debug(f"기존 데이터 파싱 중 오류: {str(e)}")
                    continue

            # 새로운 데이터 필터링
            new_data = []
            duplicate_count = 0

            for item in raw_data:
                is_duplicate = False

                # 제목 비교
                if item.get('title'):
                    item_title = item.get('title').strip().lower()
                    if item_title in existing_titles:
                        is_duplicate = True

                # URL 비교
                if not is_duplicate and item.get('url'):
                    item_url = item.get('url').strip().lower()
                    if item_url in existing_urls:
                        is_duplicate = True

                # CVE ID 비교
                if not is_duplicate and item.get('cve_id'):
                    item_cve = item.get('cve_id').strip().upper()
                    if item_cve in existing_cve_ids:
                        is_duplicate = True

                if is_duplicate:
                    duplicate_count += 1
                    logger.debug(
                        f"중복 제외: {item.get('title', item.get('cve_id', 'Unknown'))[:50]}"
                    )
                else:
                    new_data.append(item)

            logger.info(
                f"🔍 중복 검사 완료: 기존 데이터 {len(existing_data)}건, "
                f"신규 {len(new_data)}건, 중복 {duplicate_count}건"
            )

            return new_data

        except Exception as e:
            logger.warning(f"⚠️ 중복 체크 중 오류 발생, 모든 데이터 저장: {str(e)}")
            return raw_data

        finally:
            session.close()

    async def _save_collected_data(
        self,
        feed_id: str,
        raw_data: List[Dict[str, Any]],
        feed_config: Dict[str, Any]
    ) -> None:
        """수집된 데이터를 데이터베이스에 저장해요

        Args:
            feed_id: 피드 ID
            raw_data: 수집된 데이터 (필터링 후)
            feed_config: 피드 설정 정보
        """
        from zoneinfo import ZoneInfo
        SEOUL_TZ = ZoneInfo("Asia/Seoul")

        session = SessionLocal()
        try:
            # CollectedData 레코드 생성해요
            collected = CollectedData(
                feed_id=feed_id,
                raw_json_data=raw_data,
                data_source_url=feed_config.get('feed_url'),
                collection_timestamp=datetime.now(SEOUL_TZ),
                status='filtered'  # 필터링 완료 상태
            )

            session.add(collected)
            session.commit()

            logger.info(
                f"💾 데이터 저장 완료: "
                f"feed_id={feed_id}, "
                f"items={len(raw_data)}개, "
                f"collected_data_id={collected.id}"
            )

            # 저장된 데이터 샘플 로깅
            if raw_data:
                for i, item in enumerate(raw_data[:3]):
                    logger.debug(
                        f"  [{i+1}] {item.get('title', '')[:50]} | "
                        f"본문: {'있음' if item.get('content') else '없음'}"
                    )

        except Exception as e:
            logger.error(f"❌ 데이터 저장 실패: {str(e)}")
            session.rollback()
            raise

        finally:
            session.close()

    async def _preprocess_collected_data(
        self,
        feed_id: str,
        collected_items: List[Dict[str, Any]],
        feed_config: Dict[str, Any]
    ) -> None:
        """수집된 데이터에 전처리 파이프라인을 적용해요

        1단계: 텍스트 정제
        2단계: 스키마 정의
        3단계: 데이터 추출 (LLM)
        4단계: 검증
        5단계: 피드백 루프

        Args:
            feed_id: 피드 ID
            collected_items: 수집된 아이템 리스트
            feed_config: 피드 설정 정보
        """
        from zoneinfo import ZoneInfo
        SEOUL_TZ = ZoneInfo("Asia/Seoul")

        preprocessor = TextPreprocessor()
        extractor = DataExtractor()
        feedback_handler = FeedbackHandler()

        session = SessionLocal()
        try:
            for idx, item in enumerate(collected_items, 1):
                try:
                    # 추출할 텍스트 (title + content 조합)
                    title = item.get('title', '')
                    content = item.get('content', '')
                    text_to_process = f"{title}\n\n{content}".strip()

                    if not text_to_process:
                        logger.warning(f"  ⚠️ [{idx}] 처리할 콘텐츠 없음: {title[:50]}")
                        continue

                    # 1단계: 텍스트 정제
                    logger.info(f"  [1/5] 텍스트 정제: {title[:50]}...")
                    preprocessed = await preprocessor.preprocess_from_content(text_to_process)
                    logger.info(f"       정제 완료: {preprocessed['original_length']}자 → {preprocessed['cleaned_length']}자 ({len(preprocessed['chunks'])}개 청크)")

                    # 2단계: 데이터 추출 (LLM)
                    logger.info(f"  [2/5] LLM 추출 중: {title[:50]}...")
                    extracted_result = await extractor.extract(
                        text=preprocessed['main_content'],
                        source_url=item.get('url', feed_config.get('feed_url'))
                    )

                    if extracted_result.get('status') != 'success':
                        logger.warning(f"  ⚠️ [{idx}] 추출 실패: {title[:50]}")
                        logger.warning(f"       에러: {extracted_result.get('error', 'Unknown error')}")
                        logger.warning(f"       응답: {extracted_result.get('raw_response', '')[:200]}")
                        continue

                    extracted_data = extracted_result.get('data', {})
                    logger.info(f"       추출 완료: threat_id={extracted_data.get('threat_id')}, severity={extracted_data.get('severity')}")

                    # 3단계: 피드백 루프 (검증 + 재시도 + 신뢰도 평가)
                    logger.info(f"  [3/5] 피드백 루프 중: {title[:50]}...")
                    final_result = await feedback_handler.process_with_feedback(
                        text_to_process,
                        extracted_data
                    )
                    logger.info(f"       피드백 완료: status={final_result.get('status')}, "
                               f"confidence={final_result.get('confidence', {}).get('confidence_score', 0):.2f}")

                    # 4단계: 데이터베이스에 저장
                    logger.info(f"  [4/5] DB 저장 중: {title[:50]}...")
                    if final_result.get('status') == 'success':
                        processed_data = ProcessedData(
                            feed_id=feed_id,
                            threat_id=final_result['data'].get('threat_id', 'Unknown'),
                            title=final_result['data'].get('title', title),
                            summary=final_result['data'].get('summary', ''),
                            affected_systems=final_result['data'].get('affected_systems', []),
                            affected_versions=final_result['data'].get('affected_versions', []),
                            affected_components=final_result['data'].get('affected_components', []),
                            severity=final_result['data'].get('severity', 'Unknown'),
                            cvss_score=int(final_result['data'].get('cvss_score', 0)),
                            attack_vector=final_result['data'].get('attack_vector', ''),
                            attack_type=final_result['data'].get('attack_type', ''),
                            mitigation=final_result['data'].get('mitigation', []),
                            patch_available=final_result['data'].get('patch_available', False),
                            patch_version=final_result['data'].get('patch_version', ''),
                            publish_date=final_result['data'].get('publish_date', ''),
                            references=final_result['data'].get('references', []),
                            confidence_score=int(final_result.get('confidence', {}).get('confidence_score', 0) * 100),
                            quality_score=int(final_result['validation'].get('quality_score', 0) * 100),
                            processing_status='success',
                            processed_timestamp=datetime.now(SEOUL_TZ),
                            source_url=item.get('url', feed_config.get('feed_url'))
                        )
                        session.add(processed_data)
                        logger.info(f"  ✅ [{idx}] 처리 완료: {final_result['data'].get('threat_id')} - {title[:50]}")

                    else:
                        # 신뢰도 낮음 또는 검증 실패 (human_review_required)
                        processed_data = ProcessedData(
                            feed_id=feed_id,
                            threat_id=final_result.get('threat_id', 'Unknown'),
                            title=title,
                            summary=extracted_data.get('summary', ''),
                            affected_systems=extracted_data.get('affected_systems', []),
                            affected_versions=extracted_data.get('affected_versions', []),
                            affected_components=extracted_data.get('affected_components', []),
                            severity=extracted_data.get('severity', 'Unknown'),
                            cvss_score=int(extracted_data.get('cvss_score', 0)),
                            attack_vector=extracted_data.get('attack_vector', ''),
                            attack_type=extracted_data.get('attack_type', ''),
                            mitigation=extracted_data.get('mitigation', []),
                            patch_available=extracted_data.get('patch_available', False),
                            patch_version=extracted_data.get('patch_version', ''),
                            publish_date=extracted_data.get('publish_date', ''),
                            references=extracted_data.get('references', []),
                            confidence_score=int(final_result.get('confidence_score', 0) * 100) if isinstance(final_result.get('confidence_score'), float) else final_result.get('confidence_score', 0),
                            quality_score=0,
                            processing_status='needs_review',
                            processed_timestamp=datetime.now(SEOUL_TZ),
                            source_url=item.get('url', feed_config.get('feed_url'))
                        )
                        session.add(processed_data)
                        logger.warning(f"  👤 [{idx}] 인간 검토 필요: {title[:50]}")

                except Exception as e:
                    logger.error(f"  ❌ [{idx}] 전처리 실패: {str(e)}")
                    continue

            # 모든 변경 사항을 한 번에 커밋해요
            session.commit()
            logger.info(f"✅ 전처리 파이프라인 완료: {len(collected_items)}개 아이템 처리됨")

        except Exception as e:
            logger.error(f"❌ 전처리 파이프라인 오류: {str(e)}")
            session.rollback()
            raise
        finally:
            session.close()

    async def collect_initial_data(
        self,
        feed_id: str,
        feed_config: Dict[str, Any],
        days: int = 90
    ) -> Dict[str, Any]:
        """신규 피드의 초기 데이터를 수집해요

        신규 피드 추가 시 지정된 기간(기본 90일)의 데이터를
        수집해요.

        Args:
            feed_id: 피드 ID
            feed_config: 피드 설정 정보
            days: 초기 수집 기간 (일)

        Returns:
            수집 결과
        """
        logger.info(f"📊 초기 수집 시작: feed_id={feed_id}, 기간={days}일")

        # 동일한 수집 메서드를 사용해요
        # 날짜 필터링은 Collector 구현 시 추가해야 해요
        return await self.collect_from_feed(feed_id, feed_config)
