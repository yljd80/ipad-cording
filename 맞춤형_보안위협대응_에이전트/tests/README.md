# 🧪 테스트 (tests/) 폴더

애플리케이션의 기능과 보안을 검증하는 테스트 스위트예요.

## 📁 폴더 구조

```
tests/
├── __init__.py                 # 초기화 파일
├── test_collector_generator.py # Collector 동적 생성 테스트
├── test_scheduler.py           # 스케줄 관리 테스트
└── test_security.py            # 보안 기능 검증 테스트
```

## 🚀 테스트 실행

### 1. 사전 준비
```bash
# 의존성 설치 (requirements.txt에 pytest, pytest-asyncio 포함)
pip install -r requirements.txt
```

### 2. 전체 테스트 실행
```bash
# 모든 테스트 실행
pytest tests/

# 상세 출력 (verbose)
pytest tests/ -v

# 커버리지 포함
pytest tests/ --cov=src --cov-report=html
```

### 3. 특정 테스트 실행
```bash
# 특정 파일의 테스트만 실행
pytest tests/test_security.py -v

# 특정 테스트 함수 실행
pytest tests/test_security.py::test_encrypt_decrypt_api_key -v

# 특정 테스트 클래스 실행
pytest tests/test_collector_generator.py::TestCollectorGeneration -v
```

### 4. 실시간 모니터링
```bash
# 파일 변경 시 자동 재실행
pytest-watch tests/

# 또는
pytest tests/ --tb=short -q --maxfail=1
```

## 📝 테스트 파일 설명

### test_collector_generator.py
Collector 동적 생성 기능을 테스트해요.

**테스트 항목:**
- ✅ LLM이 유효한 Collector 코드 생성
- ✅ 생성된 코드가 Runtime에 실행 가능
- ✅ Collector 인스턴스 정상 생성
- ✅ Registry에 정상 등록
- ✅ 다양한 피드 타입 (API, CRAWLING) 지원

**예시:**
```python
@pytest.mark.asyncio
async def test_generate_valid_collector_code():
    """LLM이 유효한 Collector 코드를 생성해야 해요"""
    agent = CollectorGeneratorAgent()
    feed_config = {
        'feed_name': 'TestFeed',
        'feed_url': 'https://test.com',
        'collection_method': 'CRAWLING'
    }
    
    code = await agent.generate_collector_code(feed_config)
    
    # 코드에 필수 요소가 포함되었는지 확인
    assert 'class TestFeedCollector' in code
    assert 'async def collect' in code
    assert 'BaseCollector' in code
```

### test_scheduler.py
동적 스케줄 관리를 테스트해요.

**테스트 항목:**
- ✅ 스케줄러 시작/종료
- ✅ 피드 스케줄 등록
- ✅ 피드 스케줄 제거
- ✅ 유효한 Cron 표현식 처리
- ✅ 다중 피드 동시 관리

**예시:**
```python
@pytest.mark.asyncio
async def test_register_feed_schedule():
    """피드 스케줄을 정상 등록해야 해요"""
    scheduler = SchedulerManager()
    scheduler.start()
    
    feed_config = {
        'feed_name': 'TestFeed',
        'schedule_expression': '0 9 * * *'
    }
    
    await scheduler.register_feed_schedule('feed-1', feed_config)
    
    assert 'feed-1' in scheduler.get_feed_jobs()
    
    scheduler.shutdown()
```

### test_security.py
보안 기능을 검증해요.

**테스트 항목:**
- ✅ API Key 암호화/복호화
- ✅ 암호화된 키가 복호화되면 원본과 동일
- ✅ API Key 마스킹 처리
- ✅ 민감정보 로그 필터링

**예시:**
```python
def test_encrypt_decrypt_api_key():
    """API Key를 암호화/복호화 할 수 있어야 해요"""
    original_key = "sk-test-1234567890"
    
    encrypted = encrypt_api_key(original_key)
    decrypted = decrypt_api_key(encrypted)
    
    assert decrypted == original_key
    assert encrypted != original_key  # 암호화되어야 함

def test_mask_api_key():
    """API Key가 정상적으로 마스킹되어야 해요"""
    encrypted_key = "some_encrypted_key_that_is_very_long_123456"
    masked = mask_api_key(encrypted_key, visible_chars=4)
    
    assert "****" in masked
    assert len(masked) < len(encrypted_key)
    assert not encrypted_key in masked  # 원본이 보이면 안 됨
```

## 🔧 테스트 작성 가이드

### Async 테스트 작성
```python
import pytest

@pytest.mark.asyncio
async def test_async_function():
    """비동기 함수를 테스트해요"""
    result = await some_async_function()
    assert result is not None
```

### Mock 사용
```python
from unittest.mock import patch, AsyncMock

@pytest.mark.asyncio
async def test_with_mock():
    """Mock을 사용해서 외부 의존성 제거해요"""
    with patch('src.agents.base_agent.OpenAI') as mock_client:
        mock_client.return_value.chat.completions.create = AsyncMock(
            return_value=MagicMock(choices=[MagicMock(message=MagicMock(content="response"))])
        )
        
        agent = BaseAgent()
        result = agent.call_llm("test prompt")
        assert result == "response"
```

### Fixture 사용
```python
@pytest.fixture
def sample_feed_config():
    """테스트용 피드 설정 Fixture"""
    return {
        'id': 'test-feed-1',
        'feed_name': 'TestFeed',
        'feed_url': 'https://test.com',
        'collection_method': 'CRAWLING'
    }

def test_something(sample_feed_config):
    """Fixture를 사용해서 테스트해요"""
    assert sample_feed_config['feed_name'] == 'TestFeed'
```

## ⚠️ 테스트 시 주의사항

### OpenAI API Key 관리
- 테스트에서 실제 API Key 사용 금지
- Mock이나 테스트용 Key 사용
- `.env.test` 파일 사용 고려

### 데이터베이스
- 테스트 전용 DB 사용 (SQLite 메모리 DB)
- 각 테스트 후 정리
- 프로덕션 DB 건드리지 않기

### API 호출
- 외부 API 호출은 Mock 처리
- 실제 네트워크 요청 금지
- 속도와 신뢰성 보장

## 📊 커버리지 확인

```bash
# 커버리지 리포트 생성
pytest tests/ --cov=src --cov-report=html

# 브라우저에서 확인
open htmlcov/index.html  # macOS
start htmlcov/index.html # Windows
```

## 🚨 테스트 실패 해결

### 테스트가 타임아웃되면
```python
# 타임아웃 설정 (10초)
@pytest.mark.timeout(10)
def test_something():
    pass
```

### 비동기 테스트가 안 되면
```bash
# pytest-asyncio 설치 확인
pip install pytest-asyncio

# conftest.py에 설정 추가
pytest_plugins = ('pytest_asyncio',)
```

### Mock 에러
```python
# AsyncMock 사용 시
from unittest.mock import AsyncMock

# 반환값 설정
mock.return_value = await some_async_call()
```

## 📚 참고 자료

- [pytest 공식 문서](https://docs.pytest.org/)
- [pytest-asyncio](https://pytest-asyncio.readthedocs.io/)
- [unittest.mock](https://docs.python.org/3/library/unittest.mock.html)

## 🔗 CI/CD 통합

### GitHub Actions 예시
```yaml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - uses: actions/setup-python@v2
        with:
          python-version: 3.11
      - run: pip install -r requirements.txt
      - run: pytest tests/ --cov=src
```

## ✅ 개발 권장 사항

1. **TDD (Test-Driven Development)**
   - 먼저 테스트 작성
   - 그다음 기능 구현

2. **정기적 실행**
   - 커밋 전에 테스트 실행
   - CI/CD 통합으로 자동화

3. **커버리지 목표**
   - 최소 80% 이상 유지
   - 핵심 기능은 100%

