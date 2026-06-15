# 🔄 Collector 워크플로우

위협 정보를 다양한 출처에서 자동으로 수집하는 완전한 워크플로우입니다.

## 📋 시스템 아키텍처

```
┌─────────────────────────────────────────────────────────────┐
│                    사용자 (Streamlit UI)                      │
│          피드 추가/수정/삭제, 즉시 수집 요청                    │
└────────────────────────┬────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────┐
│                   FastAPI REST API                           │
│  /api/feeds (GET, POST, PUT, DELETE)                        │
│  /api/feeds/{id}/collect-now (POST)                        │
└────────────────────────┬────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────┐
│              Preset vs 동적 Collector 선택                    │
│  - Preset: FCTICollector, KRCERTCollector, ...             │
│  - 동적: LLM이 코드 생성 (generated_collector_*.py)        │
└────────────────────────┬────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────┐
│                 데이터 수집 (Collect)                         │
│  - CRAWLING: BeautifulSoup + CSS 선택자                     │
│  - API: requests + JSON 파싱                                 │
│  - 페이지네이션: 최대 300개, 연속 2개 빈 페이지 중단          │
└────────────────────────┬────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────┐
│                   중복 제거 (Filter)                          │
│  - DB 기존 데이터와 비교 (제목, URL, CVE ID)                 │
│  - 새로운 데이터만 저장                                        │
└────────────────────────┬────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────┐
│               데이터 검증 & 필터링                            │
│  - 보안 키워드 필터링                                         │
│  - 최근 3개월 데이터만                                        │
│  - Seoul 시간대로 저장                                        │
└────────────────────────┬────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────┐
│            threat_intel.db (SQLite)                         │
│  - CollectedData: 원본 데이터 (전처리 전)                    │
│  - FeedConfiguration: 피드 설정 정보                         │
└─────────────────────────────────────────────────────────────┘
```

## 🏗️ Collector 타입

### 1️⃣ Preset Collectors
사전 정의된 특정 위협 정보 출처용 Collector

```python
src/collectors/preset_collectors.py
├── FCTICollector           # FCTI API (금융보안)
├── SecurityNewsCrawler     # 보안 뉴스 크롤러 (LLM 분석)
├── KRCERTCollector        # KRCERT 취약점 공지 (페이지네이션)
└── GenericAPICrawler      # 일반 REST API
```

**특징**:
- ✅ HTML/API 구조 사전 정의
- ✅ 정확도 최적화
- ✅ 예외 처리 강화
- ✅ 상용 서비스 대응

### 2️⃣ 동적 Generated Collectors
LLM이 자동 생성하는 Collector (사용자 지정 피드)

```python
src/collectors/generated/
├── generated_collector_genians_edd0c846.py
├── generated_collector_security_blog_a1b2c3d4.py
└── ...
```

**특징**:
- 🤖 LLM (gpt-4o-mini) 자동 생성
- 🔍 페이지 구조 자동 분석 (CRAWLING)
- 📚 API 가이드 기반 (API)
- 🔄 Few-shot + Chain-of-Thought 기법

## 🔄 수집 프로세스

### Step 1: 피드 설정
```python
{
    "feed_name": "genians",
    "feed_url": "https://www.genians.co.kr/blog/threat_intelligence",
    "collection_method": "CRAWLING",  # 또는 "API"
    "api_key": "xxx",  # API 방식일 때만
    "schedule_expression": "0 0 * * *"  # 매일 자정
}
```

### Step 2: Collector 생성
```
Preset 매칭?
  ├─ Yes → 기존 Collector 사용
  └─ No → LLM 동적 생성
           ├─ 페이지 구조 분석 (CRAWLING)
           ├─ API 가이드 분석 (API)
           ├─ 코드 생성
           └─ 저장 (src/collectors/generated/)
```

### Step 3: 데이터 수집
```python
# CRAWLING 예시
page = 1
empty_count = 0
while len(items) < 300 and empty_count < 2:
    soup = BeautifulSoup(requests.get(url).content)
    new_items = soup.select('div.item')
    if not new_items:
        empty_count += 1
    items.extend(new_items)
    page += 1
```

### Step 4: 중복 제거
```python
# DB 기존 데이터와 비교
existing_titles = {d.title.lower() for d in db}
new_items = [i for i in items if i['title'].lower() not in existing_titles]
```

### Step 5: 필터링 및 저장
```python
# BaseCollector.filter_collected_items()
- 뉴스 기사 유효성 검증
- 최대 300개 제한
- 최근 3개월 (Seoul TZ)
- 보안 키워드 필터링

# DB 저장 (Seoul 시간대)
from zoneinfo import ZoneInfo
SEOUL_TZ = ZoneInfo("Asia/Seoul")
collection_timestamp = datetime.now(SEOUL_TZ)
```

## 🔐 API Key 처리

```
사용자 입력 (평문)
    ↓
encrypt_api_key() → 암호화
    ↓
DB 저장 (안전)
    ↓
피드 로드 시
decrypt_api_key() → 평문 (메모리)
    ↓
feed_config['api_key'] 추가 (API 방식만)
    ↓
Collector에 전달
```

**보안 규칙**:
- ✅ CRAWLING: feed_config에 api_key 미포함
- ✅ API: self.get_api_key() 메서드 사용
- ❌ 절대 금지: api_key = "..." 형태 변수 선언

## 📊 수집 통계

| 항목 | 값 | 설명 |
|-----|-----|------|
| 최대 수집 | 300개 | 중복 제거 전 |
| 페이지네이션 | 자동 | ?page=1, 2, ... |
| 빈 페이지 판정 | 연속 2개 | 종료 신호 |
| 시간대 | Seoul | Asia/Seoul |
| 날짜 범위 | 3개월 | 최근 90일 |
| 동시 worker | 10개 | ThreadPoolExecutor |
| 타임아웃 | 10초 | 개별 요청 |

## 📈 성능 최적화

### LLM 기반 동적 생성 개선
1. **페이지 분석**: 실제 HTML 분석으로 CSS 선택자 감지
2. **Few-shot**: 모범 예시 2-3개 제공
3. **Chain-of-Thought**: 단계별 추론 지시
4. **정보 자산 매칭**: 우리 조직 시스템 기준 필터링

### 정확도 향상
- ✅ 프롬프트 개선 (구체적인 지시)
- ✅ 코드 검증 (정규식으로 에러 패턴 제거)
- ✅ 재시도 로직 (검증 실패 시)
- ✅ 신뢰도 평가 (confidence_score)

## 🛠️ 커스터마이징

### Preset Collector 추가
```python
class NewSourceCollector(BaseCollector):
    async def collect(self) -> List[Dict]:
        # 커스텀 수집 로직
        return self.filter_collected_items(items)

# preset_collectors.py에 등록
# _find_preset_collector()에 클래스 추가
```

### 동적 생성 최적화
```python
# 프롬프트 업데이트
# src/preprocessor/data_extractor.py
few_shot_examples  # Few-shot 예시 추가
ASSET_KEYWORDS    # 정보 자산 키워드 확장
```

## 📝 로깅 및 모니터링

```
✅ 피드 추가 완료
🤖 Collector 생성 중: geniansCollector
📄 페이지 {1}: 25개 항목 수집 (누계: 45/300)
🔍 중복 제거: 12개 신규, 33개 중복 제외
💾 데이터 저장: 12건 (Seoul TZ)
✅ 수집 완료: 총 45개 (신규 12개)
```

---

**마지막 업데이트**: 2026-06-06
**버전**: 2.0 (전처리 모듈 추가)
