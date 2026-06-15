import os
from dotenv import load_dotenv

# 환경변수 로드해요
load_dotenv()

# OpenAI API 설정
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
LLM_MODEL = "gpt-4o-mini"

# Database 설정
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///threat_intel.db")

# 로깅 설정
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# FastAPI 서버 설정
API_HOST = os.getenv("API_HOST", "127.0.0.1")
API_PORT = int(os.getenv("API_PORT", 8000))

# Streamlit 포트
STREAMLIT_PORT = int(os.getenv("STREAMLIT_PORT", 8501))

# 초기 수집 기간 (일)
INITIAL_COLLECTION_DAYS = int(os.getenv("INITIAL_COLLECTION_DAYS", 90))

# 암호화 시크릿 (API Key 암호화용)
ENCRYPTION_SECRET = os.getenv("ENCRYPTION_SECRET", "default-secret-key-change-in-production")

# 설정 검증해요
def validate_settings():
    """필수 설정값이 모두 구성되어 있는지 확인해요"""
    if not OPENAI_API_KEY:
        raise ValueError("OPENAI_API_KEY 환경변수가 설정되어 있지 않아요")

    if not DATABASE_URL:
        raise ValueError("DATABASE_URL 환경변수가 설정되어 있지 않아요")

    return True
