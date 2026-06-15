# ⚡ 전처리 파이프라인 빠른 테스트

데이터가 제대로 추출되고 저장되는지 빠르게 확인하세요.

---

## 🔧 환경 준비

```bash
# Terminal 1: FastAPI 서버 시작
cd 맞춤형_보안위협대응_에이전트
uvicorn src.main:app --reload --host 127.0.0.1 --port 8000

# Terminal 2: Streamlit 시작 (선택사항)
streamlit run frontend/app.py
```

---

## 1️⃣ 전처리 파이프라인 직접 테스트

```bash
curl -X POST "http://localhost:8000/api/test/preprocessing" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "CVE-2021-44228 Apache Log4j RCE",
    "content": "A critical vulnerability has been discovered in Apache Log4j versions 2.0-2.17.0. This affects Java applications worldwide. JNDI injection attack enables remote code execution. CVSS 10.0 Critical. Update to 2.17.1 immediately.",
    "url": "https://nvd.nist.gov/vuln/detail/CVE-2021-44228"
  }' | python -m json.tool
```

### ✅ 성공 예시:
```json
{
  "status": "success",
  "message": "전처리 파이프라인 성공",
  "extracted_data": {
    "threat_id": "CVE-2021-44228",
    "title": "Apache Log4j RCE",
    "severity": "Critical",
    "cvss_score": 10,
    "affected_systems": ["Apache Log4j"],
    "confidence": 0.95,
    "processing_status": "success"
  }
}
```

### ❌ 실패 시 확인사항:
- `status` = `extraction_failed` → LLM이 JSON을 제대로 생성하지 못함
- `error` 메시지 확인
- `response_sample` 확인 (LLM 응답 샘플)

---

## 2️⃣ 저장된 데이터 조회

```bash
# 필터 없이 모든 ProcessedData 조회
curl "http://localhost:8000/api/processed-data/debug/all" | python -m json.tool
```

### 확인사항:
- `total_count` > 0인가? (0이면 데이터가 저장되지 않음)
- 각 항목에 `threat_id`가 있는가?
- `processing_status`가 `success` 또는 `needs_review`인가?

---

## 3️⃣ Advanced Filter 테스트

```bash
# 필터 없음 (모든 데이터)
curl "http://localhost:8000/api/processed-data"

# 심각도 필터
curl "http://localhost:8000/api/processed-data?severity=Critical"

# 영향받는 시스템 필터
curl "http://localhost:8000/api/processed-data?affected_system=Windows"

# 복합 필터
curl "http://localhost:8000/api/processed-data?severity=High&cvss_min=7&confidence_min=80"
```

---

## 4️⃣ Streamlit UI에서 확인

```
🔬 전처리된 위협 정보 페이지
├─ 필터 없이 조회 (우측 상단 "🔍 조회" 버튼)
└─ Advanced Filter 조건 추가 후 재조회
```

**조회 버튼을 클릭했을 때**:
- "✅ N개 데이터 발견" → 성공
- "ℹ️ 검색 조건에 맞는 데이터가 없어요" → 필터 조건 확인

---

## 📊 정상 작동 검증 체크리스트

✅ **모두 YES여야 합니다**:

```
[ ] 1. 피드가 생성되었는가?
      → curl http://localhost:8000/api/feeds

[ ] 2. 수집이 시작되었는가?
      → 로그에서 "📥" 검색

[ ] 3. 전처리 파이프라인이 실행되었는가?
      → 로그에서 "🔄 전처리 파이프라인" 검색

[ ] 4. /api/test/preprocessing이 success를 반환하는가?
      → 위의 1️⃣ 테스트

[ ] 5. /api/processed-data/debug/all에서 데이터가 있는가?
      → total_count > 0

[ ] 6. threat_id와 severity가 제대로 추출되었는가?
      → debug/all 응답의 threat_id, severity 확인

[ ] 7. Streamlit에서 필터 없이 조회하면 데이터가 나오는가?
      → 🔬 전처리된 위협 정보 페이지

[ ] 8. Advanced Filter로 데이터를 필터링할 수 있는가?
      → 각 필터를 적용해서 결과 확인
```

---

## 🐛 일반적인 문제 해결

### 문제 1: "extraction_failed"

**LLM이 JSON을 생성하지 못함**

```python
# src/preprocessor/data_extractor.py 수정
# line 138: temperature 변경

response = self.agent.call_llm(
    prompt,
    temperature=0.1,  # 0.2에서 0.1로 변경 (더 일관성 있음)
    max_tokens=1024   # 2048에서 1024로 변경 (더 빠름)
)
```

### 문제 2: threat_id가 "Unknown"

**LLM이 CVE 정보를 찾지 못함**

```python
# 입력 텍스트에 CVE 정보 확실히 포함되어 있는지 확인
# 예: "CVE-2024-1234" 또는 "vulnerability CVE 2024 1234"

# test/preprocessing 요청에서 content에 CVE 정보 추가
"content": "CVE-2024-1234 vulnerability in Apache..."
```

### 문제 3: confidence_score가 낮음 (< 70%)

**신뢰도가 낮으면 needs_review 상태**

```
이 경우 FeedbackHandler에서 confidence 평가
→ processing_status = "needs_review"
→ Streamlit에서 "👤 인간 검토 필요" 표시

신뢰도를 높이려면:
1. 입력 텍스트를 더 명확하게
2. LLM 프롬프트 개선
3. 예시(few-shot)에 유사한 케이스 추가
```

---

## 📈 성능 지표

각 단계별 예상 시간:

```
텍스트 정제:     ~0.1초
LLM 호출:        ~3-5초 ⭐ (가장 오래 걸림)
검증:            ~0.1초
피드백:          ~1초
DB 저장:         ~0.1초
─────────────────────────
아이템당 총합:   ~4-6초
30개 아이템:     ~2-3분
```

---

## 🎯 다음 단계

1. ✅ 위의 테스트 완료
2. ✅ Streamlit에서 데이터 조회 확인
3. ✅ Advanced Filter로 필터링 테스트
4. ✅ 실제 피드에서 데이터 수집 테스트

문제가 발생하면:
- 위의 "📊 정상 작동 검증 체크리스트"에서 어느 단계가 실패하는지 확인
- "🐛 일반적인 문제 해결"에서 해결책 찾기
- 로그 메시지 자세히 읽기

---

**최종 업데이트**: 2026-06-06
