"""규정 원문 준비 — PDF·XLSX에서 깨끗한 텍스트를 뽑아 '조항 단위'로 청킹한다.

규정 비종속: 특정 규정명을 가정하지 않는다.
  - 법령형 PDF(제N조 구조)  → split_articles()
  - 인증기준형 XLSX(코드·점검항목)→ load_criteria_xlsx()  (다른 모듈/단계에서 추가)
청킹 결과(Chunk)가 추출 프롬프트의 {regulation_text} 로 들어간다.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import openpyxl
import pdfplumber

# 페이지 머리말/footer 등 본문이 아닌 잡음 패턴 (규정 PDF 공통)
_NOISE = [
    re.compile(r"법제처\s*\d+\s*국가법령정보센터[^\n]*"),
]


@dataclass
class Chunk:
    """조항 하나(또는 구조 단위 하나)의 원문 조각."""
    ref: str       # 예: "제13조", "제19조의2"
    title: str     # 예: "전산자료 보호대책"
    body: str      # 본문 (제목 포함)


def clean_text(raw: str) -> str:
    """NFC 정규화 + 잡음 제거 + 과한 공백 정리(줄 구조는 보존)."""
    txt = unicodedata.normalize("NFC", raw)
    for pat in _NOISE:
        txt = pat.sub("", txt)
    txt = re.sub(r"[ \t]+", " ", txt)
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    return txt.strip()


def extract_pdf_text(path: str | Path) -> str:
    """PDF 전체 텍스트를 pdfplumber로 추출(정제 포함)."""
    with pdfplumber.open(str(path)) as pdf:
        raw = "\n".join((pg.extract_text() or "") for pg in pdf.pages)
    return clean_text(raw)


# 조 머리말: "제13조(...)" / "제19조의2(...)"
_ARTICLE = re.compile(r"(제\d+조(?:의\d+)?)\s*\(([^)]+)\)")
# 본문으로 인정할 신호(목차의 제목-나열과 구분)
_BODY_SIGNAL = re.compile(r"[①-⑮]|하여야|한다|각\s*호|수립ㆍ운용")


def split_articles(text: str, *, min_body_len: int = 40) -> list[Chunk]:
    """법령형 텍스트를 제N조 단위로 분리. 목차(제목만 나열) 조각은 버린다.

    각 조는 보통 두 번 등장(목차 + 본문). 본문 신호가 있는 조각만 남긴다.
    """
    marks = list(_ARTICLE.finditer(text))
    chunks: list[Chunk] = []
    for i, m in enumerate(marks):
        start = m.start()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        body = text[start:end].strip()
        # 목차 조각(짧고 본문 신호 없음) 제외
        if len(body) < min_body_len or not _BODY_SIGNAL.search(body):
            continue
        chunks.append(Chunk(ref=m.group(1), title=m.group(2).strip(), body=body))
    return chunks


def select(chunks: list[Chunk], refs: list[str]) -> list[Chunk]:
    """슬라이스용 — 지정한 조 번호만 고른다(전체 확장 시엔 호출 생략)."""
    want = set(refs)
    return [c for c in chunks if c.ref in want]


# ── 포맷 디스패치 ────────────────────────────────────────────────
# 확장자 → '산문 텍스트' 로더. 새 포맷은 여기에 한 줄 추가하면 된다.
# (표형 포맷 xlsx/csv 는 행 단위라 별도 로더에서 처리 — 개발노트 '다중 포맷 로더 설계' 참조)
def _load_txt(path: str | Path) -> str:
    return clean_text(Path(path).read_text(encoding="utf-8"))


PROSE_LOADERS = {
    ".pdf": extract_pdf_text,
    ".txt": _load_txt,
    ".md": _load_txt,
    # ".hwp":  loaders.hwp.load,    # 예정 (pyhwp / LibreOffice)
    # ".hwpx": loaders.hwpx.load,   # 예정 (zip+XML)
    # ".docx": loaders.docx.load,   # 예정 (python-docx)
}


def load_prose_text(path: str | Path) -> str:
    """산문형 규정 파일 → 정제 텍스트. 미지원 포맷은 안내와 함께 예외."""
    suffix = Path(path).suffix.lower()
    loader = PROSE_LOADERS.get(suffix)
    if loader is None:
        raise NotImplementedError(
            f"미지원 포맷: {suffix} — 개발노트 '다중 포맷 로더 설계' 참조. "
            f"src/loaders/{suffix.lstrip('.')}.py 추가 후 PROSE_LOADERS에 등록."
        )
    return loader(path)


# ── 표형(XLSX) 로더 ──────────────────────────────────────────────
# 규정 비종속: 특정 컬럼 구조를 가정하지 않는다. 한 행의 비어있지 않은 셀을
# 모두 이어붙여 '읽을 수 있는 텍스트'로 만들고, 행 안의 코드(예: 2.5.1)를 ref로 쓴다.
# 컬럼 해석은 코드가 하지 않고 AI 추출기가 한다.
_CODE = re.compile(r"\d+(?:\.\d+){1,}")


def load_table_chunks(path: str | Path, *, sheets: list[str] | None = None) -> list[Chunk]:
    """표형 규정 파일(.xlsx)의 각 행을 Chunk(ref·title·body)로 변환."""
    wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
    names = sheets or wb.sheetnames
    chunks: list[Chunk] = []
    for sname in names:
        ws = wb[sname]
        for ri, row in enumerate(ws.iter_rows(values_only=True), start=1):
            cells = [t for c in row if c is not None and (t := clean_text(str(c)))]
            if not cells:
                continue
            body = " | ".join(cells)
            codes = _CODE.findall(body)
            ref = max(codes, key=lambda c: c.count(".")) if codes else f"{sname}#{ri}"
            title = next((cells[k + 1] for k, c in enumerate(cells)
                          if c == ref and k + 1 < len(cells)), cells[0])
            chunks.append(Chunk(ref=ref, title=title, body=body))
    wb.close()
    return chunks


def select_prefix(chunks: list[Chunk], prefixes: list[str]) -> list[Chunk]:
    """ref가 지정 접두로 시작하는 청크만 (예: ['2.5','2.6'])."""
    return [c for c in chunks if any(c.ref.startswith(p) for p in prefixes)]


_FULL_CODE = re.compile(r"^\d+(?:\.\d+){2,}$")  # 3단계 이상 코드(1.1.1, 2.5.1 …)


def select_criteria(chunks: list[Chunk], prefixes: list[str] | None = None) -> list[Chunk]:
    """인증기준 행만 — 3단계 이상 코드. 분야 머리행·세부 점검항목행(코드없음) 제외.

    prefixes를 주면 그 분야(예: ['2.5'])로 한 번 더 좁힌다.
    """
    out = [c for c in chunks if _FULL_CODE.match(c.ref)]
    if prefixes:
        out = [c for c in out if any(c.ref.startswith(p) for p in prefixes)]
    return out
