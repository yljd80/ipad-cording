"""규정 소스 정의 + 로딩 — 추출·루브릭 단계가 공유한다.

규정 비종속: SOURCES에 한 줄 추가하면 새 규정이 들어온다(이름은 라벨, 로직은 공통).
  prose(PDF, 제N조)  → split_articles + select
  table(XLSX, 코드)  → load_table_chunks + select_prefix
"""
from __future__ import annotations

import unicodedata as u
from pathlib import Path

from . import config, ingest

# P4 전 영역 확장: 전금감 보안조항(제3장 중심) + ISMS-P 관리체계·보호대책 전체.
# (select는 범위 지정용 — 항목 추가/제외는 이 목록만 고치면 됨)
_EFS_SECURITY = [
    "제8조의2", "제8조의3",                                    # 거버넌스·직무분리
    "제9조", "제10조", "제11조",                                # 시설
    "제12조", "제13조", "제14조", "제14조의2",                   # 정보기술
    "제15조", "제16조", "제17조", "제18조", "제19조", "제19조의2",  # 정보보호
    "제20조", "제21조", "제22조",                               # 사업(구축·계약·감리)
    "제23조", "제24조", "제25조",                               # 업무지속성
    "제27조", "제28조", "제29조", "제30조",                      # 내부통제
    "제34조", "제34조의2", "제34조의3", "제36조",                # 전자금융업무 보안
    "제37조의2", "제37조의3", "제37조의4", "제37조의5", "제37조의6",  # 취약점·사고대응
]
SOURCES = [
    {"name": "전자금융감독규정", "keyword": "2026-7", "kind": "prose",
     "select": _EFS_SECURITY},
    {"name": "금융보안원 ISMS-P 점검항목", "keyword": "399", "kind": "table",
     "sheets": ["1. 관리체계 수립 및 운영", "2. 보호대책 요구사항"], "criteria": True},
]

REG_DIR = config.ROOT.parent / "규정_참고자료" / "최신규정"


def find_file(keyword: str, suffix: str) -> Path:
    for f in REG_DIR.iterdir():
        n = u.normalize("NFC", f.name)
        if keyword in n and n.endswith(suffix):
            return f
    raise SystemExit(f"규정 파일 못 찾음(키워드 {keyword!r}, {suffix}) — {REG_DIR}")


def load_source_chunks(src: dict) -> list[ingest.Chunk]:
    if src["kind"] == "prose":
        chunks = ingest.split_articles(ingest.extract_pdf_text(find_file(src["keyword"], ".pdf")))
        if src.get("select"):
            chunks = ingest.select(chunks, src["select"])
    else:
        chunks = ingest.load_table_chunks(find_file(src["keyword"], ".xlsx"), sheets=src.get("sheets"))
        if src.get("criteria"):
            chunks = ingest.select_criteria(chunks, src.get("select"))
        elif src.get("select"):
            chunks = ingest.select_prefix(chunks, src["select"])
    return chunks


def source_text(src: dict) -> str:
    return "\n\n".join(c.body for c in load_source_chunks(src))


def chunks_by_source() -> dict[str, list[ingest.Chunk]]:
    """{규정명: 청크목록} — 루브릭 빌더가 basis→원문 매핑에 사용."""
    return {src["name"]: load_source_chunks(src) for src in SOURCES}
