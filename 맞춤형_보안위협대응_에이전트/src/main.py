import asyncio
import os
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from datetime import datetime
from config.settings import validate_settings, API_HOST, API_PORT
from src.scheduler_manager import SchedulerManager
from src.agents.collector_generator_agent import CollectorGeneratorAgent
from src.agents.collection_agent import CollectionAgent
from src.utils.security import mask_api_key, encrypt_api_key, decrypt_api_key
from src.utils.database import (
    get_session,
    FeedConfiguration,
    CollectedData,
    ProcessedData,
    init_db,
    update_feed_collection_time
)
from src.collectors import unregister_collector
from src.utils.logger import logger

# 설정 검증해요
try:
    validate_settings()
except ValueError as e:
    logger.error(f"❌ 설정 검증 실패: {str(e)}")
    raise

# FastAPI 앱 초기화해요
app = FastAPI(
    title="🔄 위협 정보 수집 에이전트",
    description="다양한 출처에서 외부 위협을 수집하고 관리해요",
    version="0.1.0"
)

# 전역 객체
scheduler_mgr = SchedulerManager()
gen_agent = CollectorGeneratorAgent()
collection_agent = CollectionAgent()


# ============ 앱 시작/종료 이벤트 ============

@app.on_event("startup")
async def startup_event():
    """앱 시작 시 DB 초기화 및 스케줄러 시작해요"""
    logger.info("🚀 애플리케이션 시작 중...")

    # DB 초기화
    init_db()

    # 스케줄러 시작
    scheduler_mgr.start()

    # 기존 활성화 피드 로드 및 스케줄 등록해요
    try:
        with get_session() as session:
            active_feeds = session.query(FeedConfiguration).filter(
                FeedConfiguration.is_active == True
            ).all()

            for feed in active_feeds:
                logger.info(f"📂 활성화 피드 로드: {feed.feed_name}")

                # DB에서 암호화된 API Key를 조회하고 복호화해요 (API 방식일 때만)
                decrypted_api_key = ""
                if feed.api_key_encrypted and feed.collection_method.upper() == 'API':
                    try:
                        decrypted_api_key = decrypt_api_key(feed.api_key_encrypted)
                    except Exception as e:
                        logger.warning(f"⚠️ API Key 복호화 실패 ({feed.feed_name}): {str(e)}")

                feed_config = {
                    'id': feed.id,
                    'feed_name': feed.feed_name,
                    'feed_url': feed.feed_url,
                    'collection_method': feed.collection_method,
                    'schedule_expression': feed.schedule_expression,
                }

                # API 방식일 때만 api_key 추가
                if feed.collection_method.upper() == 'API':
                    feed_config['api_key'] = decrypted_api_key

                # Collector 생성 및 등록해요
                try:
                    await gen_agent.create_collector_instance(feed_config)
                except Exception as e:
                    logger.warning(f"⚠️ Collector 생성 실패 ({feed.feed_name}): {str(e)}")
                    continue

                # 스케줄 등록해요
                try:
                    await scheduler_mgr.register_feed_schedule(
                        feed.id,
                        feed_config,
                        collection_func=_collect_feed_job
                    )
                except Exception as e:
                    logger.warning(f"⚠️ 스케줄 등록 실패 ({feed.feed_name}): {str(e)}")

        logger.info(f"✅ 애플리케이션 시작 완료!")

    except Exception as e:
        logger.error(f"❌ 애플리케이션 시작 중 오류: {str(e)}")
        raise


@app.on_event("shutdown")
async def shutdown_event():
    """앱 종료 시 스케줄러 정지해요"""
    logger.info("⏹️ 애플리케이션 종료 중...")
    scheduler_mgr.shutdown()
    logger.info("✅ 애플리케이션 종료 완료!")


# ============ 스케줄 콜백 함수 ============

async def _collect_feed_job(feed_id: str, feed_config: dict) -> None:
    """스케줄에 의해 실행되는 수집 작업"""
    logger.info(f"🔔 스케줄 수집 작업 시작: {feed_config.get('feed_name')}")
    result = await collection_agent.collect_from_feed(feed_id, feed_config)
    logger.info(f"📊 스케줄 수집 결과: {result.get('status')}")


# ============ REST API 엔드포인트 ============

@app.get("/api/health")
async def health_check():
    """헬스 체크 엔드포인트해요"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat()
    }


@app.get("/api/feeds")
async def get_all_feeds():
    """모든 피드 설정을 조회해요 (API Key는 마스킹)"""
    try:
        with get_session() as session:
            feeds = session.query(FeedConfiguration).all()

            return {
                "status": "success",
                "data": [
                    {
                        'id': f.id,
                        'feed_name': f.feed_name,
                        'feed_url': f.feed_url,
                        'collection_method': f.collection_method,
                        'api_key': mask_api_key(f.api_key_encrypted) if f.api_key_encrypted else "-",
                        'is_active': f.is_active,
                        'schedule_expression': f.schedule_expression,
                        'last_collected_at': f.last_collected_at.isoformat() if f.last_collected_at else None,
                        'created_at': f.created_at.isoformat() if f.created_at else None,
                    }
                    for f in feeds
                ]
            }

    except Exception as e:
        logger.error(f"❌ 피드 조회 실패: {str(e)}")
        raise HTTPException(status_code=500, detail="피드 조회 중 오류가 발생했어요")


@app.post("/api/feeds")
async def create_feed(feed_data: dict):
    """새 피드를 생성하고 Collector를 자동으로 생성해요"""
    try:
        logger.info(f"📝 새 피드 생성: {feed_data.get('feed_name')}")

        # Step 1: DB에 피드 정보 저장
        with get_session() as session:
            new_feed = FeedConfiguration(
                feed_name=feed_data.get('feed_name'),
                feed_url=feed_data.get('feed_url'),
                collection_method=feed_data.get('collection_method'),
                api_key_encrypted=encrypt_api_key(feed_data.get('api_key', '')),
                is_active=feed_data.get('is_active', True),
                schedule_expression=feed_data.get('schedule_expression', '0 0 * * *'),
                integration_guide_url=feed_data.get('integration_guide_url'),
            )
            session.add(new_feed)
            session.commit()

            feed_id = new_feed.id
            feed_name = new_feed.feed_name

            # DB에서 암호화된 API Key를 조회하고 복호화해요 (API 방식일 때만)
            decrypted_api_key = ""
            if new_feed.api_key_encrypted and new_feed.collection_method.upper() == 'API':
                try:
                    decrypted_api_key = decrypt_api_key(new_feed.api_key_encrypted)
                except Exception as e:
                    logger.warning(f"⚠️ API Key 복호화 실패 ({feed_name}): {str(e)}")

            feed_config = {
                'id': feed_id,
                'feed_name': feed_name,
                'feed_url': new_feed.feed_url,
                'collection_method': new_feed.collection_method,
                'schedule_expression': new_feed.schedule_expression,
                'integration_guide': feed_data.get('integration_guide'),
            }

            # API 방식일 때만 api_key 추가
            if new_feed.collection_method.upper() == 'API':
                feed_config['api_key'] = decrypted_api_key

        # Step 2: LLM으로 Collector 자동 생성
        logger.info(f"🤖 Collector 생성 중: {feed_name}")
        await gen_agent.create_collector_instance(feed_config)

        # Step 3: 스케줄 등록
        if feed_data.get('is_active', True):
            await scheduler_mgr.register_feed_schedule(
                feed_id,
                feed_config,
                collection_func=_collect_feed_job
            )

        logger.info(f"✅ 피드 생성 완료: {feed_name}")

        return JSONResponse(
            status_code=201,
            content={
                'status': 'success',
                'message': f'"{feed_name}" 피드가 생성되었어요. Collector가 자동으로 생성되었어요.',
                'feed_id': feed_id
            }
        )

    except Exception as e:
        logger.error(f"❌ 피드 생성 실패: {str(e)}")
        raise HTTPException(status_code=400, detail=f"피드 생성 실패: {str(e)}")


@app.put("/api/feeds/{feed_id}")
async def update_feed(feed_id: str, feed_data: dict):
    """피드를 수정하고 Collector를 다시 생성해요"""
    try:
        logger.info(f"📝 피드 수정: {feed_id}")

        with get_session() as session:
            feed = session.query(FeedConfiguration).filter(
                FeedConfiguration.id == feed_id
            ).first()

            if not feed:
                raise HTTPException(status_code=404, detail="피드를 찾을 수 없어요")

            # 피드 정보 업데이트
            feed.feed_name = feed_data.get('feed_name', feed.feed_name)
            feed.feed_url = feed_data.get('feed_url', feed.feed_url)
            feed.collection_method = feed_data.get('collection_method', feed.collection_method)

            if feed_data.get('api_key'):
                feed.api_key_encrypted = encrypt_api_key(feed_data['api_key'])

            feed.is_active = feed_data.get('is_active', feed.is_active)
            feed.schedule_expression = feed_data.get('schedule_expression', feed.schedule_expression)

            session.commit()

            # DB에서 암호화된 API Key를 조회하고 복호화해요 (API 방식일 때만)
            decrypted_api_key = ""
            if feed.api_key_encrypted and feed.collection_method.upper() == 'API':
                try:
                    decrypted_api_key = decrypt_api_key(feed.api_key_encrypted)
                except Exception as e:
                    logger.warning(f"⚠️ API Key 복호화 실패 ({feed.feed_name}): {str(e)}")

            feed_config = {
                'id': feed_id,
                'feed_name': feed.feed_name,
                'feed_url': feed.feed_url,
                'collection_method': feed.collection_method,
                'schedule_expression': feed.schedule_expression,
                'integration_guide': feed_data.get('integration_guide'),
            }

            # API 방식일 때만 api_key 추가
            if feed.collection_method.upper() == 'API':
                feed_config['api_key'] = decrypted_api_key

        # Collector 재생성
        logger.info(f"🤖 Collector 재생성: {feed.feed_name}")
        await gen_agent.regenerate_collector(feed_id, feed_config)

        # 스케줄 업데이트
        if feed.is_active:
            await scheduler_mgr.update_feed_schedule(feed_id, feed_config)
        else:
            scheduler_mgr.remove_feed_schedule(feed_id)

        logger.info(f"✅ 피드 수정 완료: {feed.feed_name}")

        return {
            'status': 'success',
            'message': f'"{feed.feed_name}" 피드가 수정되었어요. Collector가 다시 생성되었어요.',
            'feed_id': feed_id
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 피드 수정 실패: {str(e)}")
        raise HTTPException(status_code=400, detail=f"피드 수정 실패: {str(e)}")


@app.delete("/api/feeds/{feed_id}")
async def delete_feed(feed_id: str):
    """피드를 삭제하고 Collector를 정리해요"""
    try:
        logger.info(f"🗑️ 피드 삭제: {feed_id}")

        with get_session() as session:
            feed = session.query(FeedConfiguration).filter(
                FeedConfiguration.id == feed_id
            ).first()

            if not feed:
                raise HTTPException(status_code=404, detail="피드를 찾을 수 없어요")

            feed_name = feed.feed_name
            session.delete(feed)
            session.commit()

        # Collector 제거
        unregister_collector(feed_id)

        # 스케줄 제거
        scheduler_mgr.remove_feed_schedule(feed_id)

        logger.info(f"✅ 피드 삭제 완료: {feed_name}")

        return {
            'status': 'success',
            'message': f'"{feed_name}" 피드와 Collector가 삭제되었어요.',
            'feed_id': feed_id
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 피드 삭제 실패: {str(e)}")
        raise HTTPException(status_code=400, detail=f"피드 삭제 실패: {str(e)}")


@app.post("/api/feeds/{feed_id}/collect-now")
async def collect_now(feed_id: str):
    """특정 피드에서 즉시 수집을 실행해요 (테스트용)"""
    try:
        logger.info(f"📥 즉시 수집 시작: {feed_id}")

        with get_session() as session:
            feed = session.query(FeedConfiguration).filter(
                FeedConfiguration.id == feed_id
            ).first()

            if not feed:
                raise HTTPException(status_code=404, detail="피드를 찾을 수 없어요")

            # DB에서 암호화된 API Key를 조회하고 복호화해요 (API 방식일 때만)
            decrypted_api_key = ""
            if feed.api_key_encrypted and feed.collection_method.upper() == 'API':
                try:
                    decrypted_api_key = decrypt_api_key(feed.api_key_encrypted)
                except Exception as e:
                    logger.warning(f"⚠️ API Key 복호화 실패 ({feed.feed_name}): {str(e)}")

            feed_config = {
                'id': feed_id,
                'feed_name': feed.feed_name,
                'feed_url': feed.feed_url,
                'collection_method': feed.collection_method,
            }

            # API 방식일 때만 api_key 추가
            if feed.collection_method.upper() == 'API':
                feed_config['api_key'] = decrypted_api_key

        # 즉시 수집 실행
        result = await collection_agent.collect_from_feed(feed_id, feed_config)

        logger.info(f"✅ 즉시 수집 완료: {result.get('status')}")

        return {
            'status': 'success',
            'data': result
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 즉시 수집 실패: {str(e)}")
        raise HTTPException(status_code=400, detail=f"수집 실행 실패: {str(e)}")


@app.get("/api/collected-data/{feed_id}")
async def get_collected_data(feed_id: str, limit: int = 100):
    """수집된 데이터를 조회해요 (원본, 전처리 전)"""
    try:
        with get_session() as session:
            feed = session.query(FeedConfiguration).filter(
                FeedConfiguration.id == feed_id
            ).first()

            if not feed:
                raise HTTPException(status_code=404, detail="피드를 찾을 수 없어요")

            data = session.query(CollectedData).filter(
                CollectedData.feed_id == feed_id
            ).order_by(CollectedData.collection_timestamp.desc()).limit(limit).all()

            return {
                'status': 'success',
                'feed_id': feed_id,
                'feed_name': feed.feed_name,
                'data_count': len(data),
                'data': [
                    {
                        'id': d.id,
                        'raw_json_data': d.raw_json_data,
                        'collection_timestamp': d.collection_timestamp.isoformat(),
                        'data_source_url': d.data_source_url,
                        'status': d.status,
                    }
                    for d in data
                ]
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 데이터 조회 실패: {str(e)}")
        raise HTTPException(status_code=500, detail="데이터 조회 중 오류가 발생했어요")


@app.get("/api/processed-data")
async def get_processed_data(
    limit: int = 100,
    offset: int = 0,
    severity: str = None,
    cvss_min: int = None,
    cvss_max: int = None,
    threat_id: str = None,
    confidence_min: int = None,
    patch_available: bool = None,
    processing_status: str = None,
    affected_system: str = None
):
    """전처리된 위협 정보를 조회해요 (Advanced Filter 지원)"""
    try:
        with get_session() as session:
            query = session.query(ProcessedData)

            # 필터링
            if severity:
                query = query.filter(ProcessedData.severity == severity)

            if cvss_min is not None:
                query = query.filter(ProcessedData.cvss_score >= cvss_min)

            if cvss_max is not None:
                query = query.filter(ProcessedData.cvss_score <= cvss_max)

            if threat_id:
                query = query.filter(ProcessedData.threat_id.ilike(f"%{threat_id}%"))

            if confidence_min is not None:
                query = query.filter(ProcessedData.confidence_score >= confidence_min)

            if patch_available is not None:
                query = query.filter(ProcessedData.patch_available == patch_available)

            if processing_status:
                query = query.filter(ProcessedData.processing_status == processing_status)

            # 영향받는 시스템 필터 (JSON 배열에서 검색)
            if affected_system:
                import json
                all_data = query.all()
                filtered_data = []
                for data in all_data:
                    try:
                        affected_systems = data.affected_systems if isinstance(data.affected_systems, list) else json.loads(str(data.affected_systems or '[]'))
                        if any(affected_system.lower() in str(sys).lower() for sys in affected_systems):
                            filtered_data.append(data)
                    except:
                        pass
                # 필터링된 데이터로 다시 쿼리 적용
                filtered_ids = [d.id for d in filtered_data]
                if filtered_ids:
                    query = session.query(ProcessedData).filter(ProcessedData.id.in_(filtered_ids))
                else:
                    # 검색 결과가 없으면 빈 리스트 반환
                    return {
                        'status': 'success',
                        'total_count': 0,
                        'limit': limit,
                        'offset': offset,
                        'data': []
                    }

            # 총 개수
            total_count = query.count()

            # 정렬 및 페이징
            data = query.order_by(ProcessedData.processed_timestamp.desc()).offset(offset).limit(limit).all()

            return {
                'status': 'success',
                'total_count': total_count,
                'limit': limit,
                'offset': offset,
                'data': [
                    {
                        'id': d.id,
                        'threat_id': d.threat_id,
                        'title': d.title,
                        'severity': d.severity,
                        'cvss_score': d.cvss_score,
                        'affected_systems': d.affected_systems,
                        'confidence_score': d.confidence_score,
                        'patch_available': d.patch_available,
                        'processing_status': d.processing_status,
                        'processed_timestamp': d.processed_timestamp.isoformat(),
                        'source_url': d.source_url,
                    }
                    for d in data
                ]
            }

    except Exception as e:
        logger.error(f"❌ 전처리 데이터 조회 실패: {str(e)}")
        raise HTTPException(status_code=500, detail="데이터 조회 중 오류가 발생했어요")


@app.post("/api/test/preprocessing")
async def test_preprocessing(payload: dict):
    """[테스트용] 전처리 파이프라인 테스트

    요청 본문:
    {
        "title": "테스트 위협",
        "content": "위협 정보 텍스트...",
        "url": "https://example.com"
    }
    """
    try:
        from src.preprocessor import TextPreprocessor, DataExtractor, FeedbackHandler

        title = payload.get('title', '테스트')
        content = payload.get('content', '')
        url = payload.get('url', 'https://test.com')

        logger.info(f"🧪 전처리 테스트 시작: {title}")

        # Step 1: 텍스트 정제
        preprocessor = TextPreprocessor()
        preprocessed = await preprocessor.preprocess_from_content(f"{title}\n\n{content}")
        logger.info(f"✅ 정제 완료: {preprocessed['original_length']}자 → {preprocessed['cleaned_length']}자")

        # Step 2: LLM 추출
        extractor = DataExtractor()
        extracted_result = await extractor.extract(
            text=preprocessed['main_content'],
            source_url=url
        )
        logger.info(f"✅ 추출 결과: {extracted_result.get('status')}")

        if extracted_result.get('status') != 'success':
            return {
                'status': 'extraction_failed',
                'error': extracted_result.get('error'),
                'response_sample': extracted_result.get('raw_response', '')[:500]
            }

        extracted_data = extracted_result.get('data', {})

        # Step 3: 피드백 루프
        feedback_handler = FeedbackHandler()
        final_result = await feedback_handler.process_with_feedback(
            f"{title}\n\n{content}",
            extracted_data
        )
        logger.info(f"✅ 피드백 완료: {final_result.get('status')}")

        return {
            'status': 'success',
            'message': '전처리 파이프라인 성공',
            'extracted_data': {
                'threat_id': final_result.get('data', {}).get('threat_id'),
                'title': final_result.get('data', {}).get('title'),
                'severity': final_result.get('data', {}).get('severity'),
                'cvss_score': final_result.get('data', {}).get('cvss_score'),
                'affected_systems': final_result.get('data', {}).get('affected_systems'),
                'confidence': final_result.get('confidence', {}).get('confidence_score'),
                'processing_status': final_result.get('status'),
            },
            'debug_info': {
                'cleaned_length': preprocessed['cleaned_length'],
                'chunk_count': preprocessed['chunk_count'],
                'llm_response_length': len(extracted_result.get('raw_response', '')),
            }
        }

    except Exception as e:
        logger.error(f"❌ 전처리 테스트 실패: {str(e)}")
        import traceback
        return {
            'status': 'error',
            'error': str(e),
            'traceback': traceback.format_exc()[:500]
        }


@app.get("/api/processed-data/debug/all")
async def debug_all_processed_data():
    """[디버그용] 모든 ProcessedData 조회 (필터 없음)"""
    try:
        with get_session() as session:
            all_data = session.query(ProcessedData).order_by(ProcessedData.processed_timestamp.desc()).limit(100).all()

            return {
                'status': 'success',
                'total_count': len(all_data),
                'data': [
                    {
                        'id': d.id,
                        'threat_id': d.threat_id,
                        'title': d.title,
                        'severity': d.severity,
                        'cvss_score': d.cvss_score,
                        'confidence_score': d.confidence_score,
                        'processing_status': d.processing_status,
                        'affected_systems': d.affected_systems,
                        'processed_timestamp': d.processed_timestamp.isoformat(),
                        'source_url': d.source_url,
                    }
                    for d in all_data
                ]
            }
    except Exception as e:
        logger.error(f"❌ 디버그 조회 실패: {str(e)}")
        return {
            'status': 'error',
            'error': str(e),
            'message': '데이터 조회 중 오류가 발생했어요'
        }


@app.get("/api/processed-data/{data_id}")
async def get_processed_data_detail(data_id: str):
    """전처리된 위협 정보 상세 조회해요"""
    try:
        with get_session() as session:
            data = session.query(ProcessedData).filter(ProcessedData.id == data_id).first()

            if not data:
                raise HTTPException(status_code=404, detail="데이터를 찾을 수 없어요")

            return {
                'status': 'success',
                'data': {
                    'id': data.id,
                    'threat_id': data.threat_id,
                    'title': data.title,
                    'summary': data.summary,
                    'severity': data.severity,
                    'cvss_score': data.cvss_score,
                    'affected_systems': data.affected_systems,
                    'affected_versions': data.affected_versions,
                    'affected_components': data.affected_components,
                    'attack_vector': data.attack_vector,
                    'attack_type': data.attack_type,
                    'mitigation': data.mitigation,
                    'patch_available': data.patch_available,
                    'patch_version': data.patch_version,
                    'publish_date': data.publish_date,
                    'references': data.references,
                    'confidence_score': data.confidence_score,
                    'quality_score': data.quality_score,
                    'processing_status': data.processing_status,
                    'processed_timestamp': data.processed_timestamp.isoformat(),
                    'source_url': data.source_url,
                }
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 상세 데이터 조회 실패: {str(e)}")
        raise HTTPException(status_code=500, detail="데이터 조회 중 오류가 발생했어요")


# ============ 앱 실행 ============

if __name__ == "__main__":
    import uvicorn

    logger.info(f"🌐 FastAPI 서버 시작: {API_HOST}:{API_PORT}")
    uvicorn.run(
        app,
        host=API_HOST,
        port=API_PORT,
        log_config=None  # 기본 로깅 비활성화 (커스텀 로거 사용)
    )
