"""내 계정에서 사용 가능한 모델 목록을 출력한다 (OpenAI 또는 Gemini 호환 서버).

사용법:
  1) framework_builder/.env 에 OPENAI_API_KEY (와 Gemini면 OPENAI_BASE_URL) 를 먼저 채운다.
  2) python3 scripts/list_models.py
  3) 출력된 목록에서 모델 하나를 골라 .env 의 OPENAI_MODEL= 에 적는다.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import config  # noqa: E402


def main() -> None:
    if not config.OPENAI_API_KEY:
        raise SystemExit(
            f"[설정 필요] OPENAI_API_KEY 가 비어 있습니다.\n"
            f"  → {config.ROOT / '.env'} 에 키를 먼저 채워주세요."
        )

    client = config.make_client()  # base_url이 있으면 그쪽(Gemini 등) 모델 목록
    models = sorted(m.id for m in client.models.list())

    # 텍스트 추출에 흔히 쓰는 후보를 먼저 보여준다.
    pref_prefixes = ("gpt-", "chatgpt", "o1", "o3", "o4", "gemini", "models/gemini")
    preferred = [m for m in models if m.startswith(pref_prefixes)]
    others = [m for m in models if m not in preferred]

    print(f"사용 가능 모델 {len(models)}개 (계정 기준)\n")
    print("── 추출에 적합한 후보 (gpt / o-시리즈) ──")
    for m in preferred:
        print("  ", m)
    if others:
        print("\n── 기타 (임베딩·음성·이미지 등 포함) ──")
        for m in others:
            print("  ", m)
    print(f"\n고른 모델 id를 {config.ROOT / '.env'} 의  OPENAI_MODEL=  에 적어주세요.")


if __name__ == "__main__":
    main()
