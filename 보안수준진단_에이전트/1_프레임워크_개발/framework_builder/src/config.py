"""환경 설정 로더 — `.env`에서 (OpenAI 호환) 키·모델·서버 주소를 읽는다.

키는 코드에 하드코딩하지 않는다. `framework_builder/.env` 한 곳에만 채운다.
(.env 는 .gitignore 로 커밋에서 제외됨)

제공사 전환: 코드는 OpenAI 호환 `chat.completions` 표준만 쓴다. OPENAI_BASE_URL을
Gemini의 OpenAI 호환 엔드포인트로 바꾸면 그대로 Gemini로 동작하고, 비우면 OpenAI로
동작한다. 즉 제공사 전환은 .env(키·모델·base_url)만 바꾸면 된다.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent  # framework_builder/
load_dotenv(ROOT / ".env")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "").strip()
# 독립 검토자 모델 — 병합 후보 적대적 검토용. 제안자(OPENAI_MODEL)와 다른 계열이면
# 맹점이 달라 독립성↑. 미설정 시 메인 모델로 폴백(독립성 경고).
OPENAI_REVIEW_MODEL = os.getenv("OPENAI_REVIEW_MODEL", "").strip()
# OpenAI 호환 서버 주소. 비우면 OpenAI 기본 서버.
# Gemini로 쓰려면: https://generativelanguage.googleapis.com/v1beta/openai/
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "").strip()


def review_model() -> tuple[str, bool]:
    """검토자 모델과 '독립 여부'를 반환. 미설정이면 메인 모델 폴백(독립 False)."""
    if OPENAI_REVIEW_MODEL and OPENAI_REVIEW_MODEL != OPENAI_MODEL:
        return OPENAI_REVIEW_MODEL, True
    return OPENAI_MODEL, False


def require_openai() -> tuple[str, str]:
    """키·모델이 채워졌는지 확인하고 (key, model)을 반환. 비었으면 안내 후 종료."""
    missing = [
        name
        for name, val in (("OPENAI_API_KEY", OPENAI_API_KEY), ("OPENAI_MODEL", OPENAI_MODEL))
        if not val
    ]
    if missing:
        raise SystemExit(
            f"[설정 필요] {', '.join(missing)} 가 비어 있습니다.\n"
            f"  → {ROOT / '.env'} 파일을 열어 채워주세요. (.env.example 참고)\n"
            f"  → 모델 목록 확인: python3 scripts/list_models.py"
        )
    return OPENAI_API_KEY, OPENAI_MODEL


def make_client():
    """OpenAI SDK 클라이언트 생성. OPENAI_BASE_URL이 있으면 그쪽(예: Gemini 호환)으로 향한다.

    base_url은 항상 명시적으로 넘긴다. .env에 OPENAI_BASE_URL=(빈 값)이 있으면 dotenv가
    빈 문자열을 환경변수에 넣고 SDK가 이를 잘못된 주소로 오인하므로, 빈 값이면 OpenAI
    기본 주소로 대체한다.
    """
    from openai import OpenAI

    base_url = OPENAI_BASE_URL or "https://api.openai.com/v1"
    return OpenAI(api_key=OPENAI_API_KEY, base_url=base_url)


def complete_json(model: str, system: str, user: str,
                  schema_name: str, schema: dict) -> dict:
    """system+user 메시지로 chat.completions 호출 → 파싱된 JSON dict 반환.

    chat.completions·response_format(json_schema)는 OpenAI·Gemini(OpenAI 호환) 양쪽에서
    동작하는 표준 형식이다. 구조화 출력(스키마 강제)으로 환각·형식 이탈을 막는다.
    """
    client = make_client()
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system},
                  {"role": "user", "content": user}],
        response_format={
            "type": "json_schema",
            "json_schema": {"name": schema_name, "schema": schema, "strict": True},
        },
    )
    return json.loads(resp.choices[0].message.content)
