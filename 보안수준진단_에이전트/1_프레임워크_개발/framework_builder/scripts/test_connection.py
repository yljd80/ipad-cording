"""연결 테스트 — .env의 키·모델·서버(base_url)로 최소 호출을 1회 수행한다.

OpenAI·Gemini(OpenAI 호환 엔드포인트) 양쪽에서 동작한다.
사용법: python3 scripts/test_connection.py
성공하면 모델의 짧은 응답을, 실패하면 원인을 출력한다.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import config  # noqa: E402


def main() -> None:
    key, model = config.require_openai()
    server = config.OPENAI_BASE_URL or "OpenAI 기본 서버"
    print(f"키: …{key[-6:]} (길이 {len(key)})  |  모델: {model!r}  |  서버: {server}")

    client = config.make_client()
    try:
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "한 단어로만 답하세요: 연결되었나요?"}],
        )
        print("✅ 호출 성공 — 응답:", resp.choices[0].message.content.strip())
    except Exception as e:  # noqa: BLE001
        print("❌ 호출 실패:", type(e).__name__)
        print("   ", str(e)[:300])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
