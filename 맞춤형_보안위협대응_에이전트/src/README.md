# 📦 소스코드 (src/) 폴더

애플리케이션의 핵심 소스코드를 관리하는 폴더예요.

## 📁 폴더 구조

```
src/
├── __init__.py                  # 초기화 (DB 초기화)
├── main.py                      # FastAPI 메인 엔드포인트
├── scheduler_manager.py         # 동적 스케줄 관리 (APScheduler)
│
├── agents/                      # LLM 기반 Agent
│   ├── __init__.py
│   ├── base_agent.py            # OpenAI gpt-4o-mini 기반 에이전트
│   ├── collector_generator_agent.py  # ⭐ Collector 동적 생성 Agent
│   └── collection_agent.py      # 위협 정보 수집 실행 Agent
│
├── collectors/                  # 외부 위협 데이터 수집기
│   ├── __init__.py              # Collector Registry 관리
│   ├── base_collector.py        # 추상 기본 클래스
│   └── preset_collectors.py     # 기본 수집처 (FCTI, 보안뉴스 등)
│
└── utils/                       # 공통 유틸리티 모듈
    ├── __init__.py
    ├── database.py              # SQLAlchemy 모델 및 DB 연결
    ├── security.py              # API Key 암호화/복호화/마스킹
    └── logger.py                # 민감정보 보호 로거
```

## 🎯 주요 모듈 설명

### agents/ - LLM 기반 Agent

#### base_agent.py
- OpenAI `gpt-4o-mini` 모델 사용
- 토큰 사용량 로깅
- 민감정보 보호

**주요 클래스:**
```python
class BaseAgent:
    def call_llm(prompt: str) -> str
    def _log_token_usage(response) -> None
```

#### collector_generator_agent.py ⭐ (핵심)
- 피드 정보를 분석하여 Collector 코드 자동 생성
- LLM이 생성한 코드를 런타임에 실행
- 레지스트리에 등록

**주요 메서드:**
```python
async def generate_collector_code(feed_config: dict) -> str
async def create_collector_instance(feed_config: dict) -> Collector
async def regenerate_collector(feed_id: str, feed_config: dict) -> None
```

#### collection_agent.py
- 등록된 Collector를 사용해 실제 수집 실행
- 수집 데이터 DB 저장
- 병렬 수집 지원

**주요 메서드:**
```python
async def collect_from_feed(feed_id: str, feed_config: dict) -> dict
async def collect_batch(feed_configs: list) -> list
async def collect_initial_data(feed_id: str, days: int) -> dict
```

### collectors/ - 외부 데이터 수집

#### base_collector.py
모든 수집기의 추상 기본 클래스예요.

**구현 필수 메서드:**
```python
@abstractmethod
async def collect(self) -> List[Dict[str, Any]]:
    """위협 정보를 수집해요"""
    pass
```

#### preset_collectors.py
기본 제공 수집처들이예요.

**포함 클래스:**
- `FCTICollector` - FCTI 위협정보 API
- `SecurityNewsCrawler` - 보안뉴스 크롤링
- `GenericAPICrawler` - 범용 API 수집

### utils/ - 공통 유틸리티

#### database.py
- SQLAlchemy 데이터 모델 정의
- FeedConfiguration, CollectedData 테이블
- DB 세션 관리

#### security.py
- API Key 암호화/복호화
- 마스킹 처리 (웹UI용)
- 민감정보 로그 필터링

#### logger.py
- 커스텀 로거 설정
- API Key 같은 민감정보를 자동 마스킹
- 에이전트별 로깅

## 🚀 사용 흐름

```
1. 사용자 (Streamlit)
   ↓
2. FastAPI (main.py) REST 엔드포인트
   ↓
3. CollectorGeneratorAgent
   - 피드 정보 분석
   - LLM이 Collector 코드 생성
   - 런타임에 코드 실행
   ↓
4. Collector Registry (__init__.py)
   - 생성된 Collector 등록
   ↓
5. SchedulerManager
   - 백그라운드 스케줄 등록 (APScheduler)
   ↓
6. 지정된 시간에 자동 실행
   - CollectionAgent.collect_from_feed()
   ↓
7. Database (database.py)
   - 원본 데이터 저장 (전처리 전)
```

## 🔐 보안 주의사항

### API Key 관리
✅ **반드시 해요:**
- `.env` 파일에만 저장
- 환경변수로만 로드
- 사용할 때만 복호화
- 로그에는 출력 금지

❌ **절대 금지:**
- 코드에 하드코딩
- 프롬프트에 포함
- 응답에 포함

### 로깅
- `src/utils/logger.py` 사용
- 민감정보는 자동 마스킹
- 안전한 정보만 기록

## 📝 개발 가이드

### 새로운 Collector 만드는 법

LLM이 자동으로 생성하므로 수동 생성은 불필요해요.
하지만 수동으로 만들려면:

```python
from src.collectors.base_collector import BaseCollector

class MyCollector(BaseCollector):
    """나의 수집기"""

    async def collect(self) -> List[Dict[str, Any]]:
        """데이터를 수집해요"""
        try:
            # 수집 로직
            data = []
            return data
        except Exception as e:
            logger.error(f"수집 실패: {str(e)}")
            return []
```

### 새로운 Agent 만드는 법

```python
from src.agents.base_agent import BaseAgent

class MyAgent(BaseAgent):
    """나의 에이전트"""

    def my_method(self):
        # self.call_llm(prompt) 사용
        result = self.call_llm("프롬프트...")
        return result
```

## 🧪 테스트

```bash
# 모든 테스트 실행
pytest tests/

# 특정 모듈 테스트
pytest tests/test_collector_generator.py

# 커버리지 포함
pytest --cov=src tests/
```

## 🔗 관련 문서

- [FastAPI 문서](https://fastapi.tiangolo.com/)
- [SQLAlchemy 문서](https://docs.sqlalchemy.org/)
- [APScheduler 문서](https://apscheduler.readthedocs.io/)
- [OpenAI API 문서](https://platform.openai.com/docs/api-reference)

## 📊 시스템 아키텍처

```
┌─────────────────────────────────────────────┐
│            Streamlit Frontend               │
│        (frontend/app.py)                    │
└──────────────┬──────────────────────────────┘
               │ HTTP REST API
               ↓
┌─────────────────────────────────────────────┐
│          FastAPI (main.py)                  │
│  ├─ POST /api/feeds                         │
│  ├─ PUT /api/feeds/{feed_id}                │
│  ├─ DELETE /api/feeds/{feed_id}             │
│  ├─ POST /api/feeds/{feed_id}/collect-now   │
│  └─ GET /api/collected-data/{feed_id}       │
└──────────────┬──────────────────────────────┘
               │
      ┌────────┴─────────┐
      ↓                  ↓
┌──────────────┐  ┌────────────────────┐
│ Scheduler    │  │ CollectorGenerator  │
│ Manager      │  │ Agent (gpt-4o-mini) │
│ (APScheduler)│  │                    │
└────────┬─────┘  └────────┬───────────┘
         │                  │
         └──────────┬───────┘
                    ↓
         ┌──────────────────────┐
         │ Collector Registry   │
         │ (동적 Collector 관리) │
         └──────────┬───────────┘
                    │
                    ↓
          ┌─────────────────┐
          │ Collection Agent │
          │ (실제 수집 실행)  │
          └────────┬────────┘
                   │
                   ↓
          ┌─────────────────┐
          │  Database       │
          │ (SQLAlchemy)    │
          └─────────────────┘
```

