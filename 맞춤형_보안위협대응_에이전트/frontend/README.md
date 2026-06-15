# 🎨 웹 프론트엔드 (frontend/) 폴더

Streamlit으로 구현된 웹 사용자 인터페이스 폴더예요.

## 📁 폴더 구조

```
frontend/
├── __init__.py       # 초기화 파일
└── app.py            # Streamlit 메인 애플리케이션
```

## 🎯 주요 기능

### 📊 대시보드
- 시스템 상태 확인
- 피드 통계 (전체, 활성, 비활성, 수집완료)
- 피드 목록 및 상태 표시

### 🔧 피드 설정 관리
#### 📝 새 피드 추가
- 피드명, URL, 호출방식 입력
- API Key 안전하게 입력 (비밀번호 필드)
- Cron 표현식으로 스케줄 설정
- 활성화/비활성화 선택

#### ✏️ 기존 피드 수정
- 피드 선택 후 정보 수정
- API Key 업데이트 (빈칸은 기존 유지)
- 스케줄 변경
- 활성화 상태 변경

### 📥 수집 데이터 조회
- 피드별 수집 데이터 조회
- 즉시 수집 실행 (테스트용)
- 수집된 JSON 데이터 시각화

## 🚀 실행 방법

### 1. 사전 준비
```bash
# 프로젝트 폴더로 이동
cd 맞춤형_보안위협대응_에이전트

# 의존성 설치
pip install -r requirements.txt

# .env 파일 설정
cp .env.example .env
# .env 파일에서 OPENAI_API_KEY 설정
```

### 2. FastAPI 서버 시작 (별도 터미널)
```bash
# FastAPI 서버 실행 (기본 포트: 8000)
python -m uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Streamlit 애플리케이션 실행
```bash
# 웹 브라우저에서 자동으로 열려요 (기본 포트: 8501)
streamlit run frontend/app.py
```

## 📝 페이지별 설명

### 📊 대시보드 페이지
- **시스템 상태**: API 서버 연결 상태 표시
- **피드 통계**: 4가지 주요 지표
- **피드 목록**: 각 피드의 상세 정보 (Expander 형태)

### 🔧 피드 설정 관리 페이지

#### Tab 1: 📝 새 피드 추가
```
입력 필드:
- 피드명 (필수)
- 웹 URL (필수)
- 호출 방식: API / CRAWLING
- API Key (선택사항, 비밀번호 필드)
- 스케줄 (필수, Cron 표현식)
- 활성화 (체크박스)

제출 시:
1. FastAPI로 피드 저장
2. gpt-4o-mini로 Collector 자동 생성
3. APScheduler에 스케줄 등록
4. 완료 메시지 표시
```

#### Tab 2: ✏️ 기존 피드 수정
```
선택 후:
1. 기존 값으로 폼 채우기
2. 필요한 필드 수정
3. API Key는 새 값만 입력 (선택)
4. 제출하면 Collector 재생성
```

### 📥 수집 데이터 조회 페이지
```
기능:
1. 피드 선택
2. 마지막 수집 시간 표시
3. [🔄 즉시 수집] 버튼으로 수동 수집
4. 최근 수집 데이터 10개 표시
5. JSON 형식으로 시각화 (Expander)
```

## 🔐 보안 기능

### API Key 보호
✅ **구현 사항:**
- 입력 필드: `type="password"` 사용
- 목록 표시: 마스킹 처리 (`****...****`)
- 전송: HTTPS(프로덕션에서)
- 저장: 암호화 저장 (DB)

### 민감정보 비표시
- API Key, 토큰 등은 웹에서 표시하지 않음
- 필요한 정보만 마스킹하여 표시

## 🎨 UI/UX 특징

### 아이콘 사용
- 🔄 수집 관련
- 📊 대시보드
- 🔧 설정
- 📝 작성
- ✏️ 수정
- 🗑️ 삭제

### 색상 구분
- **Green (success)**: 성공 메시지
- **Red (error)**: 오류 메시지
- **Yellow (warning)**: 경고 메시지

### Expander (접을 수 있는 섹션)
- 피드 상세 정보
- 수집 데이터 세부 사항

## 🔧 API 연결

Streamlit은 다음 FastAPI 엔드포인트를 호출해요:

| 메서드 | 엔드포인트 | 설명 |
|--------|-----------|------|
| GET | `/api/health` | 시스템 상태 확인 |
| GET | `/api/feeds` | 모든 피드 조회 |
| POST | `/api/feeds` | 새 피드 생성 |
| PUT | `/api/feeds/{feed_id}` | 피드 수정 |
| DELETE | `/api/feeds/{feed_id}` | 피드 삭제 |
| POST | `/api/feeds/{feed_id}/collect-now` | 즉시 수집 |
| GET | `/api/collected-data/{feed_id}` | 수집 데이터 조회 |

**API 기본 URL:**
```python
API_BASE_URL = f"http://{API_HOST}:{API_PORT}/api"
# 기본값: http://0.0.0.0:8000/api
```

## 📊 Cron 표현식 가이드

```
분 시 일 월 요일

예시:
- 0 9,12,14 * * *       = 매일 9시, 12시, 14시
- 0 */4 * * *           = 4시간마다
- 0 7 * * *             = 매일 7시
- 0 0 * * 0             = 매주 일요일
- 0 0 1 * *             = 매달 1일
```

## 🚨 트러블슈팅

### "API 서버가 응답하지 않아요"
- FastAPI 서버가 실행 중인지 확인해요
- 포트 8000이 사용 가능한지 확인해요
- 방화벽 설정을 확인해요

### "피드 생성 실패: ..."
- OpenAI API Key가 유효한지 확인해요
- 네트워크 연결을 확인해요
- FastAPI 로그를 확인해요

### "수집 데이터가 보이지 않아요"
- 피드에 수집된 데이터가 있는지 확인해요
- 스케줄에 따라 자동 수집되거나, [🔄 즉시 수집]으로 수동 수집해요

## 📚 Streamlit 참고

- [Streamlit 공식 문서](https://docs.streamlit.io/)
- [Streamlit API 레퍼런스](https://docs.streamlit.io/library/api-reference)
- [Streamlit 커뮤니티](https://discuss.streamlit.io/)

## 🔗 관련 파일

- 메인 서버: `src/main.py`
- 설정: `config/settings.py`
- 데이터베이스: `src/utils/database.py`

