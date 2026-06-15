"""추출 결과 검증 — 근거(quote)가 원문에 실재하는지 대조(환각 방지) + 스키마 점검.

핵심: 모델이 인용한 basis.quote 가 실제 규정 원문에 있는지 확인.
공백·줄바꿈 차이는 무시하고 비교한다.
"""
from __future__ import annotations

import re
import unicodedata


def _norm(s: str) -> str:
    """비교용 정규화 — NFC + 모든 공백 제거."""
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", s or ""))


def verify_quotes(controls: list[dict], source_text: str) -> list[dict]:
    """각 점검사항의 모든 근거 quote가 원문에 있으면 verified=True.

    하나라도 원문에 없으면 verified=False + 어떤 ref가 빗나갔는지 기록.
    (폐기하지 않고 표시 — 사람이 감수할 수 있도록)
    """
    src = _norm(source_text)
    for c in controls:
        missing = [b.get("ref", "?") for b in c.get("basis", []) if _norm(b.get("quote", "")) not in src]
        c["verified"] = not missing
        if missing:
            c["verify_missing"] = missing
    return controls


def summarize(controls: list[dict]) -> str:
    total = len(controls)
    ok = sum(1 for c in controls if c.get("verified"))
    return f"점검사항 {total}개 · 근거검증 통과 {ok}개 · 미검증 {total - ok}개"
