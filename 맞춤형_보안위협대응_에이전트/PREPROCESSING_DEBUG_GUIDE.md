# 🔍 전처리 파이프라인 진단 가이드

## 문제: "0개 데이터 발견"

전처리된 위협 정보가 조회되지 않는 경우 진단하는 방법입니다.

---

## 1️⃣ 진단 단계별 확인

### Step 1: 전처리 파이프라인 테스트

**목적**: LLM 추출이 제대로 작동하는지 확인

```bash
curl -X POST "http://localhost:8000/api/test/preprocessing" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Apache Log4j Remote Code Execution",
    "content": "A critical vulnerability has been discovered in Apache Log4j versions 2.0 through 2.17.0. This affects millions of Java applications. The vulnerability allows remote code execution through JNDI injection. CVSS score is 10.0. Users should upgrade to version 2.17.1 or later immediately.",
    "url": "https://security.example.com/log4j"
  }'
```

**응답 예시 (성공)**:
```json
{
  "status": "success",
  "message": "전처리 파이프라인 성공",
  "extracted_data": {
    "threat_id": "CVE-2021-44228",
    "title": "Apache Log4j Remote Code Execution",
    "severity": "Critical",
    "cvss_score": 10,
    "affected_systems": ["Apache Log4j"],
    "confidence": 0.95,
    "processing_status": "success"
  },
  "debug_info": {
    "cleaned_length": 280,
    "chunk_count": 1,
    "llm_response_length": 450
  }
}
```

**응답 예시 (실패)**:
```json
{
  "status": "extraction_failed",
  "error": "JSON 파싱 실패",
  "response_sample": "LLM 응답 내용..."
}
```

---

### Step 2: 저장된 데이터 확인

**목적**: ProcessedData 테이블에 실제로 데이터가 저장되었는지 확인

```bash
# 필터 없이 모든 데이터 조회
curl "http://localhost:8000/api/processed-data/debug/all"
```

**응답 예시**:
```json
{
  "status": "success",
  "total_count": 15,
  "data": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "threat_id": "CVE-2024-1234",
      "title": "Critical Vulnerability in WebServer",
      "severity": "Critical",
      "cvss_score": 9,
      "confidence_score": 92,
      "processing_status": "success",
      "affected_systems": ["Apache", "Nginx"],
      "processed_timestamp": "2026-06-06T16:30:00+09:00"
    }
  ]
}
```

---

## 2️⃣ 문제별 진단

### 문제 A: Step 1에서 "extraction_failed"

**원인**: LLM이 JSON을 제대로 생성하지 못함

**해결**:
```python
# 1. 프롬프트 개선 (temperature 낮추기)
# data_extractor.py line 138: temperature=0.1로 변경

# 2. LLM 응답 샘플 확인
# response_sample의 처음 500자 확인
# "CVE-" 또는 "threat_id"가 포함되는지 확인

# 3. 입력 텍스트 확인
# title과 content에 threat 정보가 충분한지 확인
```

### 문제 B: Step 2에서 "total_count: 0"

**원인**: 
- 전처리 파이프라인이 실행되지 않음
- 수집된 데이터가 없음
- 전처리 중 모두 실패함

**진단**:
```bash
# 1. 수집된 데이터 확인
curl "http://localhost:8000/api/feeds"

# 2. 최근 로그 확인
# FastAPI 로그에서 "🔄 전처리 파이프라인 시작" 검색

# 3. CollectedData 테이블 확인
# (추가 엔드포인트 필요)
```

### 문제 C: Step 2에서 데이터는 있지만 필터링으로 0개

**원인**: Advanced Filter 조건이 너무 까다움

**확인**:
```bash
# 필터 없이 조회
curl "http://localhost:8000/api/processed-data"

# 필터 추가해가며 테스트
curl "http://localhost:8000/api/processed-data?severity=Critical"
curl "http://localhost:8000/api/processed-data?confidence_min=50"
curl "http://localhost:8000/api/processed-data?cvss_min=0&cvss_max=10"
```

---

## 3️⃣ 로그에서 확인할 키워드

FastAPI/Streamlit 실행 로그를 확인하며 다음 키워드를 찾으세요:

### 성공 시나리오:
```
📥 genians 수집 시작
📊 수집된 데이터: 총 50개
🔍 중복 제거 결과: 30개 신규 데이터
🔄 genians 전처리 파이프라인 시작
  [1/5] 텍스트 정제: CVE-2024-1234...
       정제 완료: 5000자 → 4800자 (1개 청크)
  [2/5] LLM 추출 중: CVE-2024-1234...
       추출 완료: threat_id=CVE-2024-1234, severity=Critical
  [3/5] 피드백 루프 중: CVE-2024-1234...
       피드백 완료: status=success, confidence=0.92
  [4/5] DB 저장 중: CVE-2024-1234...
  ✅ [1] 처리 완료: CVE-2024-1234
✅ 전처리 파이프라인 완료: 30개 아이템 처리됨
```

### 실패 시나리오:
```
❌ 추출 실패: JSONDecodeError
⚠️ [1] 추출 실패: CVE-2024-1234
       에러: JSON 파싱 실패
       응답: {{"threat_id": "CVE-2024-1234"... (불완전)
👤 [2] 인간 검토 필요: CVE-2024-1234
       신뢰도: 0.65 (< 0.7 임계값)
```

---

## 4️⃣ 수동 데이터 추가 (테스트용)

전처리 파이프라인을 건너뛰고 테스트 데이터를 추가하려면:

```python
# src/utils/database.py에 추가

from src.utils.database import SessionLocal, ProcessedData
from datetime import datetime
from zoneinfo import ZoneInfo

session = SessionLocal()
SEOUL_TZ = ZoneInfo("Asia/Seoul")

processed = ProcessedData(
    feed_id="test-feed",
    threat_id="CVE-2024-TEST",
    title="Test Vulnerability",
    summary="This is a test vulnerability",
    severity="Critical",
    cvss_score=9,
    affected_systems=["Windows", "Apache"],
    confidence_score=95,
    quality_score=90,
    processing_status="success",
    processed_timestamp=datetime.now(SEOUL_TZ)
)

session.add(processed)
session.commit()
print("테스트 데이터 추가 완료!")
session.close()
```

---

## 5️⃣ 성능 최적화 팁

### LLM 응답 시간이 오래 걸리는 경우:

```python
# 1. Temperature 조정 (data_extractor.py line 138)
temperature=0.2  # 현재값
temperature=0.1  # 더 빠르고 일관성 높음
temperature=0.0  # 가장 빠르지만 창의성 낮음

# 2. Max tokens 줄이기
max_tokens=2048  # 현재값
max_tokens=1024  # 더 짧은 응답
```

### ProcessedData 조회가 느린 경우:

```bash
# 페이지네이션 사용
curl "http://localhost:8000/api/processed-data?limit=10&offset=0"
curl "http://localhost:8000/api/processed-data?limit=10&offset=10"
```

---

## 6️⃣ 체크리스트

✅ **순서대로 확인하세요**:

- [ ] FastAPI 서버 실행 중: `uvicorn src.main:app --reload`
- [ ] Streamlit 서버 실행 중: `streamlit run frontend/app.py`
- [ ] 피드가 생성되었는가: `curl http://localhost:8000/api/feeds`
- [ ] 수집이 시작되었는가: 로그에서 "📥" 검색
- [ ] 전처리가 실행되었는가: 로그에서 "🔄 전처리" 검색
- [ ] ProcessedData에 데이터가 저장되었는가: Step 2 테스트
- [ ] Streamlit에서 조회되는가: 필터 없이 조회
- [ ] 필터링이 정상인가: 각 필터 하나씩 테스트

---

## 문의 및 추가 분석

위 단계를 거쳐서:
1. `/api/test/preprocessing` 응답 결과
2. `/api/processed-data/debug/all` 응답 결과
3. 로그 메시지 (특히 "🔄 전처리" 부터)

이 정보를 공유해주면 더 구체적인 진단이 가능합니다!
