# 📋 설정 (config/) 폴더

환경설정과 관련된 모든 파일을 관리하는 폴더예요.

## 📁 폴더 구조

```
config/
├── __init__.py          # 초기화 파일
└── settings.py          # 환경설정 로드 및 검증
```

## 📄 파일 설명

### settings.py
- 환경변수(`.env`)에서 모든 설정을 로드해요
- OpenAI API Key, Database URL, 로깅 설정 등을 관리해요
- 필수 설정값 검증을 제공해요

**주요 설정값:**
```python
OPENAI_API_KEY        # gpt-4o-mini를 위한 OpenAI API Key
DATABASE_URL          # SQLAlchemy 데이터베이스 URL
LOG_LEVEL             # 로깅 레벨 (INFO, DEBUG 등)
API_HOST, API_PORT    # FastAPI 서버 주소
INITIAL_COLLECTION_DAYS  # 신규 피드 초기 수집 기간
ENCRYPTION_SECRET     # API Key 암호화용 시크릿
```

## 🔐 보안 규칙

✅ **반드시 지켜야 할 것:**
- 모든 민감정보는 `.env` 파일에만 저장해요
- `.env` 파일은 Git에 커밋하지 않아요 (`.gitignore` 등록)
- `.env.example`에는 KEY 이름만 기재해요
- 코드에는 절대 API Key를 하드코딩하지 마세요

❌ **금지 사항:**
- settings.py에 API Key 직접 작성
- 설정 파일에 평문 저장
- 로그에 민감정보 출력

## 🚀 사용 방법

### 1. 환경변수 설정
```bash
# .env.example을 참고해서 .env 파일 생성
cp .env.example .env

# .env 파일에 실제 값 입력
OPENAI_API_KEY=your_actual_key_here
DATABASE_URL=sqlite:///./feeds.db
```

### 2. 설정 로드 (애플리케이션에서)
```python
from config.settings import OPENAI_API_KEY, DATABASE_URL

# settings.py가 자동으로 .env를 로드해요
```

### 3. 설정 검증
```python
from config.settings import validate_settings

# 필수 설정값이 모두 있는지 확인해요
validate_settings()
```

## 📝 환경변수 목록

| 변수명 | 설명 | 기본값 | 필수 |
|--------|------|--------|------|
| `OPENAI_API_KEY` | gpt-4o-mini API Key | - | ✅ 필수 |
| `DATABASE_URL` | SQLAlchemy DB URL | `sqlite:///./feeds.db` | ✅ 필수 |
| `LOG_LEVEL` | 로깅 레벨 | `INFO` | ❌ 선택 |
| `API_HOST` | FastAPI 호스트 | `0.0.0.0` | ❌ 선택 |
| `API_PORT` | FastAPI 포트 | `8000` | ❌ 선택 |
| `STREAMLIT_PORT` | Streamlit 포트 | `8501` | ❌ 선택 |
| `INITIAL_COLLECTION_DAYS` | 초기 수집 기간(일) | `90` | ❌ 선택 |
| `ENCRYPTION_SECRET` | API Key 암호화 시크릿 | 기본값 | ⚠️ 프로덕션 변경 필수 |

## 🔧 트러블슈팅

### "OPENAI_API_KEY 환경변수가 설정되어 있지 않아요"
- `.env` 파일이 있는지 확인해요
- `OPENAI_API_KEY=...` 값이 설정되어 있는지 확인해요
- 애플리케이션을 재시작해요

### "DATABASE_URL이 설정되어 있지 않아요"
- DATABASE_URL이 유효한지 확인해요
- SQLite 경로가 생성 가능한 위치인지 확인해요

## 📚 참고

- [python-dotenv 문서](https://python-dotenv.readthedocs.io/)
- [SQLAlchemy 연결 문자열](https://docs.sqlalchemy.org/en/20/core/engines.html)
