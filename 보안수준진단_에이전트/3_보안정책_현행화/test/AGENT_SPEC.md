# 증적자료 생성 에이전트 (Evidence Agent) 사양서

## 1. 에이전트 개요

금융기관의 보안정책 현행화 단계(3단계)에서 필요한 **94개의 증적자료(기록, 정책, 절차, 보고서 등)를 자동으로 생성**하는 에이전트입니다.

### 핵심 기능
- **문서명 기반 자동 분류**: 94개 항목을 타입별로 자동 분류 (로그, 리스트, 정책, 절차, 계획, 보고서, 구성도 등)
- **AI 기반 콘텐츠 생성**: OpenAI GPT-4.1-mini를 사용하여 회사유형과 규모에 맞는 실제 데이터 생성
- **다중 포맷 지원**: Excel(.xlsx), Word(.docx), PDF(.pdf), Markdown(.md)
- **병렬 처리**: 10개의 동시 워커로 빠른 생성
- **항목별 맞춤형 컬럼**: 각 Excel 항목이 올바른 컬럼 구조로 생성

---

## 2. 아키텍처

```
generate_evidence.py          # 진입점 (CLI 파라미터 파싱)
     ↓
EvidenceGenerator             # 메인 오케스트레이터
  ├─ ai_service.py          # AI 통합, 타입 분류, 컬럼 정의
  ├─ parallel_handler.py     # 병렬 처리 (ThreadPoolExecutor)
  └─ generators/            # 포맷별 생성기
      ├─ base_generator.py   # 공통 기능
      ├─ excel_generator.py  # Excel 생성
      ├─ word_generator.py   # Word 생성
      ├─ pdf_generator.py    # PDF 생성 (한글 폰트 지원)
      └─ markdown_generator.py # Markdown 생성
```

---

## 3. 최근 수정사항 (핵심 버그 수정)

### 1️⃣ 순번 중복 문제 해결
**문제**: Excel 파일에서 순번 컬럼이 두 번 출력되어 데이터 컬럼이 밀림
- 기존: 순번 → 순번 → 사원ID → 이름 → ...
- 수정: 순번 → 사원ID → 이름 → ... (중복 제거)

**원인**: excel_generator.py에서 AI가 이미 포함한 순번을 다시 추가함

**해결책**:
```python
# has_sequence 플래그로 순번 존재 여부 판단
has_sequence = columns and columns[0] in ['순번', '번호', '항번']

if has_sequence:
    # AI가 이미 순번 포함 → 그대로 사용
    for col_idx, value in enumerate(row_data, 1):
        ...
else:
    # 순번 없음 → 추가
    cell.value = row_idx  # 첫 컬럼만
    for col_idx, value in enumerate(row_data, 2):  # 2부터 시작
        ...
```

### 2️⃣ 항목별 맞춤형 컬럼 구현
**문제**: 모든 Excel 파일이 동일한 로그 포맷으로 생성됨
- 예: 교육 이수 기록 → [순번, 사원ID, 이름, 부서, 시간, 액션, 결과, 비고] (❌ 잘못됨)
- 필요: [순번, 사원ID, 이름, 부서, 교육명, 이수율, 이수일자, 강사, 비고] (✅ 맞음)

**해결책**: ITEM_MAPPING 재구성
```python
ITEM_MAPPING = {
    'log': {
        'items': {
            '교육 이수 기록': {'fields': ['순번', '사원ID', '이름', '부서', '교육명', '이수율', '이수일자', '강사', '비고']},
            '관리자 계정 권한 설정 내역': {'fields': ['순번', '사원ID', '이름', '직급', '권한', '부여일', '부여자', '권한범위', '비고']},
            ...
        }
    },
    'list': {
        'items': {
            'IP 관리대장': {'fields': ['순번', 'IP주소', '호스트명', '용도', '담당부서', '담당자', '할당일', '비고']},
            '계정 권한 목록': {'fields': ['순번', '사원ID', '이름', '부서', '계정ID', '권한레벨', '할당일', '비고']},
            ...
        }
    }
}

# 메서드 추가
def _get_item_fields(self, item_name: str, item_type: str) -> list:
    """아이템의 맞춤형 컬럼 반환"""
    type_mapping = self.ITEM_MAPPING.get(item_type, {})
    items = type_mapping.get('items', {})
    if isinstance(items, dict) and item_name in items:
        return items[item_name].get('fields', [])
    return ['순번', '항목', '내용', '상태', '비고']
```

### 3️⃣ JSON 파싱 오류 해결
**문제**: AI 프롬프트에서 item_fields (Python 리스트)를 그냥 삽입 → 유효하지 않은 JSON
- 프롬프트: `"columns": ['순번', '사원ID', ...],` → 이건 JSON이 아님
- 파싱 오류: `Expecting ',' delimiter`

**해결책**:
```python
import json

item_fields = self._get_item_fields(item_name, item_type)
columns_json = json.dumps(item_fields, ensure_ascii=False)  # JSON 문자열로 변환

prompt = f"""
JSON 응답 형식:
{{
  "file_format": "xlsx",
  "data": {{
    "columns": {columns_json},  # 유효한 JSON 배열
    "rows": [[데이터], ...]
  }}
}}
"""
```

---

## 4. 현재 구현 상태

### 완료된 기능 ✅

| 항목 | 상태 | 비고 |
|------|------|------|
| 94개 항목 분류 | ✅ | log, log_with_ip, log_with_db, list, policy, plan, procedure, report, meeting, diagram, document |
| 다중 포맷 생성 | ✅ | Excel, Word, PDF, Markdown |
| 병렬 처리 | ✅ | 10개 워커 ThreadPoolExecutor |
| 한글 폰트 (PDF) | ✅ | malgun.ttf 자동 로드 |
| API 키 보안 | ✅ | .env 기반, .gitignore 등재 |
| 파일명 안전화 | ✅ | 특수문자 제거 |
| 순번 중복 제거 | ✅ | has_sequence 플래그 |
| 항목별 맞춤형 컬럼 | ✅ | ITEM_MAPPING 및 _get_item_fields |
| JSON 포맷 수정 | ✅ | json.dumps() 적용 |

### 테스트 결과
```
행운은행, 200명, 2026-06-11 기준

생성 완료: 93개 파일
- Excel: 32개
- Word: 48개  
- PDF: 6개
- Markdown: 6개

오류: 1개 (교육 이수 기록 JSON 파싱 - 이전 버전)
→ 현재 버전에서 json.dumps() 적용으로 해결됨
```

---

## 5. 타입별 컬럼 정의 (상세)

### Log 타입
```
교육 이수 기록
├─ 순번: 행 번호
├─ 사원ID: 26[5자리]
├─ 이름: 한글명
├─ 부서: 본점/전산센터/영업점
├─ 교육명: 교육 제목
├─ 이수율: %
├─ 이수일자: YYYY-MM-DD
├─ 강사: 강사명
└─ 비고: 추가 설명

관리자 계정 권한 설정 내역
├─ 순번
├─ 사원ID
├─ 이름
├─ 직급
├─ 권한: Admin/User/Viewer 등
├─ 부여일: YYYY-MM-DD
├─ 부여자: 승인자명
├─ 권한범위: 시스템 목록
└─ 비고

권한 부여·변경·회수 이력
├─ 순번
├─ 사원ID
├─ 이름
├─ 부서
├─ 권한: 변경할 권한명
├─ 변경전: 이전 권한
├─ 변경후: 새로운 권한
├─ 변경자: 승인자
├─ 변경일: YYYY-MM-DD HH:MM:SS
└─ 비고
```

### List 타입
```
IP 관리대장
├─ 순번
├─ IP주소: 192.168.x.x
├─ 호스트명: server-001
├─ 용도: 거래시스템 등
├─ 담당부서: 본점/전산센터
├─ 담당자: 담당자명
├─ 할당일: YYYY-MM-DD
└─ 비고

계정 권한 목록
├─ 순번
├─ 사원ID
├─ 이름
├─ 부서
├─ 계정ID: 로그인 ID
├─ 권한레벨: 1~5 단계
├─ 할당일: YYYY-MM-DD
└─ 비고
```

---

## 6. 주의사항 & 수정 가이드

### ⚠️ 새 항목 추가 시

1. **ITEM_MAPPING에 명시적 정의**
   ```python
   'log': {
     'items': {
       '새로운 항목': {'fields': ['순번', '필드1', '필드2', ...]}
     }
   }
   ```

2. **컬럼 순서 중요** (AI 응답 순서와 일치해야 함)
   ```
   프롬프트의 필수 컬럼 순서 = 실제 Excel의 컬럼 순서
   ```

3. **타입별 프롬프트 확인**
   - log 타입: _build_prompt()의 log 섹션에서 항목 언급
   - list 타입: _build_prompt()의 list 섹션에서 항목 언급

### ⚠️ 기존 항목 수정 시

1. **컬럼 순서 변경 금지**
   ```python
   # ❌ 틀림
   ['순번', '이름', '사원ID', ...]  # 순서 변경

   # ✅ 맞음
   ['순번', '사원ID', '이름', ...]   # 기존 순서 유지
   ```

2. **필드 추가 시 마지막에만 추가**
   ```python
   # ❌ 틀림
   ['순번', '신규필드', '사원ID', '이름', ...]  # 중간에 삽입

   # ✅ 맞음
   ['순번', '사원ID', '이름', ..., '신규필드']  # 마지막에 추가
   ```

### ⚠️ AI 프롬프트 수정 시

1. **JSON 포맷 유지**
   ```json
   {
     "file_format": "xlsx",
     "data": {
       "columns": [...],
       "rows": [[...], ...]
     }
   }
   ```

2. **json.dumps()로 컬럼 변환**
   ```python
   columns_json = json.dumps(item_fields, ensure_ascii=False)
   # 프롬프트: "columns": {columns_json}
   ```

---

## 7. 향후 개선계획

### Phase 2: 데이터 정교화
- [ ] 샘플 데이터 생성 가이드 강화
- [ ] 회사 규모별 데이터 수량 세분화
- [ ] 업종별 도메인 특화 콘텐츠

### Phase 3: 자동화 고도화
- [ ] 생성된 문서 검증 (필수 섹션 체크)
- [ ] 부분 실패 시 재시도 로직
- [ ] API 응답 캐싱 (동일 프롬프트)

### Phase 4: 사용성 향상
- [ ] 웹 UI (FastAPI + 브라우저)
- [ ] 템플릿 커스터마이징
- [ ] 진행률 시각화

---

## 8. 트러블슈팅

| 증상 | 원인 | 해결책 |
|------|------|--------|
| "순번이 두 번" | has_sequence 로직 미적용 | excel_generator.py 76-94줄 확인 |
| 모든 Excel이 로그 포맷 | _get_item_fields 미호출 | ai_service.py 295줄 log 섹션 확인 |
| JSON 파싱 오류 | columns를 리스트로 그냥 전달 | columns_json = json.dumps(...) 적용 |
| 한글 깨짐 (PDF) | malgun.ttf 미설치 | C:\Windows\Fonts\malgun.ttf 확인 |
| API 키 오류 | .env 파일 없음 | .env 생성, OPENAI_API_KEY 입력 |

