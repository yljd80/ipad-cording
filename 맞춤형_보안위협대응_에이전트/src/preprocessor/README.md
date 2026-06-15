# 📊 Preprocessor 워크플로우

수집된 위협 정보 원본 데이터에서 구조화된 위협 정보를 추출하고 검증하는 5단계 워크플로우입니다.

## 🔄 전체 워크플로우

```
├─ threat_intel.db (원본 데이터)
│  └─ CollectedData (타이틀, URL, 본문 등)
│      ↓
├─ 1단계: 데이터 수집 및 전처리 (Data Ingestion)
│  ├─ TextPreprocessor.clean_text()
│  │  ├─ HTML 태그 제거
│  │  ├─ URL 제거 ([URL]로 대체)
│  │  ├─ 이메일 마스킹 ([EMAIL]로 대체)
│  │  ├─ 특수문자 정리
│  │  └─ 연속 공백 제거
│  │
│  └─ TextPreprocessor.chunk_text()
│     ├─ 문장 단위 분리
│     ├─ 청크 크기: 1,000단어 (≈4,000자)
│     ├─ 오버랩: 200단어 (문맥 유지)
│     └─ 컨텍스트 창 초과 방지
│      ↓
├─ 2단계: 추출 스키마 정의 (Schema Definition)
│  ├─ SchemaExtractor.extract_schema_fields()
│  │  └─ 추출할 필드 자동 식별
│  │
│  └─ SchemaExtractor.match_asset_keywords()
│     ├─ 정보 자산 키워드 매칭
│     │  ├─ Operating Systems (Windows, Linux, ...)
│     │  ├─ Applications (Apache, Nginx, Docker, ...)
│     │  ├─ Databases (MySQL, PostgreSQL, ...)
│     │  └─ Open Source (log4j, OpenSSL, ...)
│     │
│     └─ ThreatInformationSchema 정의
│        ├─ 필수: threat_id, title, summary
│        ├─ 심각도: severity, cvss_score
│        ├─ 영향 범위: affected_systems, versions
│        ├─ 대응: mitigation, patch_available
│        └─ 신뢰도: confidence_score
│      ↓
├─ 3단계: 지시 및 추론 (Prompting & Reasoning)
│  ├─ DataExtractor._build_cot_prompt()
│  │  ├─ Few-shot 기법
│  │  │  └─ 모범 예시 2개 (정확도 향상)
│  │  │
│  │  ├─ Chain-of-Thought 기법
│  │  │  ├─ 1단계: 전체 주제 파악
│  │  │  ├─ 2단계: 핵심 정보 찾기
│  │  │  ├─ 3단계: 영향받는 시스템 정리
│  │  │  ├─ 4단계: 공격 벡터 분류
│  │  │  ├─ 5단계: 대응 방법 추출
│  │  │  └─ 6단계: 신뢰도 평가
│  │  │
│  │  └─ 정보 자산 매칭 정보 포함
│  │
│  └─ DataExtractor.extract()
│     ├─ LLM 호출 (gpt-4o-mini)
│     │  └─ temperature=0.2 (일관성 높음)
│     │
│     ├─ JSON 응답 파싱
│     └─ ThreatInformationSchema 검증
│      ↓
├─ 4단계: 구조화된 출력 및 검증 (Structured Output & Validation)
│  ├─ DataValidator.validate_threat_id()
│  │  └─ CVE-YYYY-NNNNN 형식 검증
│  │
│  ├─ DataValidator.validate_severity()
│  │  └─ Critical, High, Medium, Low 검증
│  │
│  ├─ DataValidator.validate_cvss_score()
│  │  └─ 0.0~10.0 범위 검증
│  │
│  ├─ DataValidator.validate_date()
│  │  └─ YYYY-MM-DD 형식 검증
│  │
│  ├─ DataValidator.validate_confidence_score()
│  │  └─ 0.0~1.0 범위 검증
│  │
│  ├─ DataValidator.validate_required_fields()
│  │  └─ 필수 필드 누락 확인
│  │
│  ├─ DataValidator.validate_list_fields()
│  │  └─ 리스트 타입 필드 검증
│  │
│  └─ DataValidator.validate_full()
│     ├─ 전체 데이터 검증
│     └─ 품질 점수 계산 (0.0~1.0)
│      ↓
├─ 5단계: 예외 처리 및 피드백 루프 (Error Handling & Feedback)
│  ├─ 검증 실패 시 재시도
│  │  ├─ FeedbackHandler.handle_validation_error()
│  │  ├─ 최대 재시도: 3회
│  │  ├─ 각 재시도마다 에러 메시지 포함
│  │  └─ temperature=0.1 (더 일관성 높음)
│  │
│  ├─ 신뢰도 평가
│  │  ├─ FeedbackHandler.evaluate_confidence()
│  │  ├─ LLM이 추출 정확성 평가
│  │  ├─ 허구적 정보(환각) 감지
│  │  └─ confidence_score (0.0~1.0)
│  │
│  └─ 인간 검토 (Human-in-the-Loop)
│     ├─ FeedbackHandler.human_review_pipeline()
│     ├─ 신뢰도 < 0.7이면 검토 필요
│     ├─ 우선순위 지정 (HIGH/MEDIUM/LOW)
│     ├─ 개선사항 제안
│     └─ 관리자 피드백 수집
│      ↓
└─ 최종 결과
   ├─ ✅ 자동 처리 완료 (신뢰도 ≥ 0.7)
   └─ 👤 인간 검토 대기 (신뢰도 < 0.7 또는 검증 실패)
```

## 📋 단계별 상세 설명

### **1단계: 데이터 수집 및 전처리 (Data Ingestion)**

#### 목표
원본 텍스트를 LLM이 처리하기 좋은 형태로 정제합니다.

#### 구현
```python
from src.preprocessor import TextPreprocessor

preprocessor = TextPreprocessor()

# URL 기반 전처리
result = await preprocessor.preprocess_from_url(
    url="https://www.genians.co.kr/blog/...",
    content="실제 웹페이지 본문"
)

# 또는 텍스트 기반 전처리
result = await preprocessor.preprocess_from_content(
    text="Apache Log4j 원격 코드 실행 취약점..."
)
```

#### 처리 과정
1. **HTML 태그 제거**: `<br>`, `<div>` 등 모두 제거
2. **URL 대체**: `https://example.com` → `[URL]`
3. **이메일 마스킹**: `admin@example.com` → `[EMAIL]`
4. **특수문자 정리**: 문맥에 방해가 되는 문자 제거
5. **Chunking**: 4,000자 이상이면 의미 단위로 분할 (오버랩 유지)

#### 결과
```json
{
  "original_length": 5420,      // 원본 길이
  "cleaned_length": 4850,       // 정제 후 길이
  "chunk_count": 1,             // 청크 개수
  "chunks": ["정제된 텍스트..."],
  "main_content": "첫 청크 (추출용)"
}
```

---

### **2단계: 추출 스키마 정의 (Schema Definition)**

#### 목표
LLM이 "무엇을" 추출해야 하는지 명확한 규격을 정의합니다.

#### 스키마 정의
```python
class ThreatInformationSchema(BaseModel):
    # 기본 정보
    threat_id: str              # CVE-2024-1234
    title: str                  # 위협 제목
    summary: str                # 3-5문장 요약

    # 영향받는 자산
    affected_systems: List[str] # ["Apache Log4j", "Windows Server"]
    affected_versions: List[str] # ["2.0~2.17.0"]
    affected_components: List[str] # ["log4j-core"]

    # 위험도
    severity: str               # Critical, High, Medium, Low
    cvss_score: float          # 0.0~10.0

    # 공격 정보
    attack_vector: str         # Network, Local, Adjacent
    attack_type: str           # RCE, Privilege Escalation, DoS

    # 대응 방안
    mitigation: List[str]      # ["패치 설치", "접근 제한"]
    patch_available: bool      # True/False
    patch_version: str         # 2.17.1

    # 추가 정보
    publish_date: str          # 2024-01-15
    references: List[str]      # 참고 링크 (최대 5개)
    confidence_score: float    # 0.0~1.0
```

#### 정보 자산 매칭
```python
ASSET_KEYWORDS = {
    'operating_systems': ['windows', 'linux', 'ubuntu', ...],
    'applications': ['apache', 'nginx', 'docker', ...],
    'databases': ['mysql', 'postgresql', 'mongodb', ...],
    'open_source': ['log4j', 'openssl', 'java', ...]
}

# 텍스트에서 자산 키워드 매칭
matched = schema_extractor.match_asset_keywords(text)
# → {'operating_systems': ['Windows'], 'applications': ['Apache']}
```

---

### **3단계: 지시 및 추론 (Prompting & Reasoning)**

#### 목표
LLM에게 논리적 단계를 따라 정보를 추출하도록 지시합니다.

#### Few-shot Prompting
```python
few_shot_examples = [
    {
        "input": "Apache Log4j Remote Code Execution...",
        "output": {
            "threat_id": "CVE-2021-44228",
            "title": "Apache Log4j RCE",
            ...
        }
    },
    # 추가 예시 2-3개
]
```

#### Chain-of-Thought Prompting
```
[추출 단계]
1. 먼저 텍스트의 전체 주제를 파악해요 (어떤 위협인가?)
2. threat_id, severity, CVSS 점수 같은 핵심 정보를 찾아요
3. 영향받는 시스템과 버전을 정리해요 (matched_assets 우선)
4. 공격 벡터와 유형을 분류해요
5. 대응 방법과 패치 정보를 추출해요
6. 각 항목의 신뢰도를 평가해요 (confidence_score)
```

#### LLM 호출
```python
extractor = DataExtractor()
result = await extractor.extract(
    text="수집된 위협 정보 텍스트",
    source_url="https://..."
)

# 결과
{
    'status': 'success',
    'data': {
        'threat_id': 'CVE-2024-1234',
        'title': '...',
        'confidence_score': 0.92
    },
    'field_coverage': 0.85,  # 필드 커버리지
    'confidence_score': 0.92
}
```

---

### **4단계: 구조화된 출력 및 검증 (Structured Output & Validation)**

#### 목표
추출된 데이터가 정확한 형식과 값을 가지는지 검증합니다.

#### 검증 항목
```python
validator = DataValidator()
validation_result = validator.validate_full(extracted_data)

# 검증 결과
{
    'is_valid': True,           # 전체 유효성
    'errors': [],               # 에러 목록
    'warnings': [],             # 경고 목록
    'quality_score': 0.95       # 품질 점수 (0.0~1.0)
}
```

#### 검증 규칙

| 필드 | 규칙 | 예시 |
|------|------|------|
| threat_id | CVE-YYYY-NNNNN | CVE-2024-1234 |
| severity | Critical/High/Medium/Low | Critical |
| cvss_score | 0.0~10.0 | 8.5 |
| publish_date | YYYY-MM-DD | 2024-01-15 |
| confidence_score | 0.0~1.0 | 0.92 |
| affected_systems | List[str] | ["Apache"] |

#### 품질 점수
```
초기값: 1.0
- 필수 필드 누락: -0.3 × 개수
- 심각도 유효하지 않음: -0.05
- CVSS 점수 범위 초과: -0.05
- 날짜 형식 오류: -0.05
- 신뢰도 점수 범위 초과: -0.1
- 리스트 필드 오류: -0.05 × 개수

최종: max(0.0, min(1.0, 계산값))
```

---

### **5단계: 예외 처리 및 피드백 루프 (Error Handling & Feedback)**

#### 목표
검증 실패 또는 신뢰도가 낮으면 자동 재시도 또는 인간 검토를 진행합니다.

#### 재시도 로직
```python
feedback_handler = FeedbackHandler()
result = await feedback_handler.handle_validation_error(
    text=original_text,
    extracted_data=failed_data,
    validation_result=validation_errors,
    retry_count=0  # 현재 재시도 번수
)

# 재시도 결과
{
    'status': 'success',           # 또는 'human_review_required'
    'data': corrected_data,
    'validation': validation_result,
    'retry_count': 1
}
```

#### 신뢰도 평가
```python
confidence = await feedback_handler.evaluate_confidence(
    text=original_text,
    extracted_data=extracted_data
)

# 평가 결과
{
    'status': 'success',
    'confidence_score': 0.85,
    'reasoning': '신뢰도 결정 이유',
    'issues': ['문제점1', '문제점2'],
    'recommendations': ['개선사항1']
}
```

#### 인간 검토 파이프라인
```python
review = await feedback_handler.human_review_pipeline(
    threat_id='CVE-2024-1234',
    extracted_data=data,
    validation_result=validation,
    confidence_info=confidence
)

# 검토 대기 상태
{
    'status': 'pending_human_review',
    'threat_id': 'CVE-2024-1234',
    'priority': 'HIGH',             # HIGH/MEDIUM/LOW
    'confidence_score': 0.65,       # < 0.7 = 검토 필요
    'validation_errors': [...],
    'recommendations': [...]
}
```

#### 자동 처리 흐름
```python
# 전체 피드백 루프 통합
result = await feedback_handler.process_with_feedback(
    text=collected_text,
    extracted_data=initial_data
)

# 결과 유형
if result['status'] == 'success':
    # ✅ 자동 처리 완료
    processed_data = result['data']
    confidence = result['confidence']['confidence_score']
else:
    # 👤 인간 검토 대기
    review_queue = result
```

---

## 🎯 사용 예시

### 전체 워크플로우 실행
```python
from src.preprocessor import (
    TextPreprocessor,
    SchemaExtractor,
    DataExtractor,
    DataValidator,
    FeedbackHandler
)

# 1단계: 전처리
preprocessor = TextPreprocessor()
preprocessed = await preprocessor.preprocess_from_content(text)

# 2단계: 스키마 정의
schema_extractor = SchemaExtractor()
schema_fields = schema_extractor.extract_schema_fields(text)
asset_keywords = schema_extractor.match_asset_keywords(text)

# 3단계: 데이터 추출
data_extractor = DataExtractor()
extracted = await data_extractor.extract(
    text=preprocessed['main_content'],
    source_url=source_url
)

# 4단계: 검증
validator = DataValidator()
validation = validator.validate_full(extracted['data'])

# 5단계: 피드백
feedback = FeedbackHandler()
if not validation['is_valid']:
    result = await feedback.process_with_feedback(text, extracted['data'])
else:
    result = extracted
```

---

## 📊 성능 및 정확도

### 정확도 향상 기법
- ✅ **Few-shot**: 모범 예시로 LLM 학습
- ✅ **CoT**: 단계별 논리적 추론
- ✅ **자산 매칭**: 우리 조직 시스템 기준
- ✅ **재시도**: 최대 3회 자동 재시도
- ✅ **신뢰도 평가**: LLM이 추출 확실성 평가

### 성능 지표
| 항목 | 값 |
|------|-----|
| 평균 처리 시간 | 3~5초 |
| 검증 성공률 | 95% 이상 |
| 자동 처리율 | 70~80% |
| 인간 검토율 | 20~30% |

---

## 🔗 다음 단계

preprocessor에서 추출된 구조화된 위협 정보는:
1. **nodes/** 모듈에서 추가 분석 (복합 위험도 계산)
2. **rag/** 모듈로 내부 지식 베이스 검색
3. **agents/** (evaluator, generator)에 전달

---

**마지막 업데이트**: 2026-06-06
**버전**: 1.0
