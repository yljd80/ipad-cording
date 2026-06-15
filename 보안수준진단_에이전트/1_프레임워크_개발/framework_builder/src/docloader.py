"""증빙 문서 로더 — 회사 보안정책 등 다양한 형식을 텍스트로 변환(증빙 자동채움 입력용).

확장자 → 로더 디스패치. 새 형식은 로더 함수 하나만 추가하면 된다.
지원: .txt/.md, .pdf, .docx, .hwpx, .xlsx, .csv
미지원(변환 안내): .hwp(구 바이너리), .doc(구 워드), .xls(구 엑셀) — PDF/DOCX/XLSX로 변환 권장.
"""
from __future__ import annotations

import csv as _csv
import io
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from . import ingest

SUPPORTED = {".txt", ".md", ".pdf", ".docx", ".hwpx", ".xlsx", ".csv"}
NEEDS_CONVERT = {".hwp", ".doc", ".xls"}


class UnsupportedFormat(Exception):
    pass


def _load_txt(path: Path) -> str:
    return ingest._load_txt(path) if hasattr(ingest, "_load_txt") else path.read_text(
        encoding="utf-8", errors="ignore")


def _load_pdf(path: Path) -> str:
    return ingest.extract_pdf_text(path)


def _load_docx(path: Path) -> str:
    from docx import Document  # python-docx
    doc = Document(str(path))
    parts = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
    for table in doc.tables:                       # 표는 행 단위로
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            if any(cells):
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def _load_hwpx(path: Path) -> str:
    """HWPX(신형 한글, zip/XML) 텍스트 추출 — Contents/section*.xml의 텍스트 노드."""
    texts: list[str] = []
    with zipfile.ZipFile(str(path)) as z:
        names = [n for n in z.namelist()
                 if n.startswith("Contents/section") and n.endswith(".xml")]
        for name in sorted(names):
            try:
                root = ET.fromstring(z.read(name))
            except ET.ParseError:
                continue
            for el in root.iter():
                if el.tag.endswith("}t") and el.text:   # OWPML 텍스트 런(hp:t)
                    texts.append(el.text)
    return " ".join(texts)


def _load_xlsx(path: Path) -> str:
    """엑셀(.xlsx) 전 시트를 행→텍스트로. 수식은 계산값(data_only)으로."""
    from openpyxl import load_workbook
    wb = load_workbook(str(path), read_only=True, data_only=True)
    parts: list[str] = []
    for ws in wb.worksheets:
        rows = []
        for row in ws.iter_rows(values_only=True):
            cells = [str(c).strip() for c in row if c is not None and str(c).strip()]
            if cells:
                rows.append(" | ".join(cells))
        if rows:
            parts.append(f"### 시트: {ws.title}\n" + "\n".join(rows))
    wb.close()
    return "\n\n".join(parts)


def _load_csv(path: Path) -> str:
    """CSV를 행→텍스트로. 인코딩 utf-8 → cp949 순으로 시도(한국 파일 대응)."""
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "cp949"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", errors="ignore")
    out = []
    for row in _csv.reader(io.StringIO(text)):
        cells = [c.strip() for c in row if c and c.strip()]
        if cells:
            out.append(" | ".join(cells))
    return "\n".join(out)


_LOADERS = {
    ".txt": _load_txt, ".md": _load_txt, ".pdf": _load_pdf,
    ".docx": _load_docx, ".hwpx": _load_hwpx, ".xlsx": _load_xlsx, ".csv": _load_csv,
}


def load_text(path: str | Path) -> str:
    """단일 파일을 텍스트로. 미지원 형식은 UnsupportedFormat."""
    path = Path(path)
    ext = path.suffix.lower()
    if ext in NEEDS_CONVERT:
        raise UnsupportedFormat(
            f"{ext}는 직접 읽기 미지원(구 바이너리). PDF/DOCX로 변환해 넣어주세요: {path.name}")
    if ext not in _LOADERS:
        raise UnsupportedFormat(f"지원하지 않는 형식 {ext}: {path.name}")
    return _LOADERS[ext](path)


def load_evidence(path: str | Path, *, log=print) -> str:
    """파일 또는 폴더를 읽어 하나의 증빙 텍스트로. 폴더는 지원 파일만, 미지원은 경고.

    각 파일은 '## [파일명]' 헤더를 붙여 합친다.
    """
    path = Path(path)
    if path.is_file():
        return load_text(path)
    if not path.is_dir():
        raise FileNotFoundError(f"증빙 경로 없음: {path}")

    texts, skipped = [], []
    for f in sorted(path.iterdir()):
        if not f.is_file() or f.name.lower() in ("readme.md",) or f.name.startswith("."):
            continue
        try:
            t = load_text(f)
            if t.strip():
                texts.append(f"## [{f.name}]\n{t}")
        except UnsupportedFormat as e:
            skipped.append(f.name)
            log(f"  ⚠ 건너뜀: {e}")
    if skipped:
        log(f"  (미지원 {len(skipped)}건 — 변환 후 다시 넣어주세요: {', '.join(skipped)})")
    if not texts:
        log("  ⚠ 읽은 증빙이 없습니다(폴더가 비었거나 지원 형식 없음).")
    return "\n\n".join(texts)
