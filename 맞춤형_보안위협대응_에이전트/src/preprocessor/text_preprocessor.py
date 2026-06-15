"""1단계: 데이터 수집 및 전처리 (Data Ingestion)

HTML 태그 제거, 불필요한 공백 정리, 광고성 문구 제거, Chunking 처리해요.
"""

import re
from typing import List, Dict, Any
from src.utils.logger import logger


class TextPreprocessor:
    """텍스트 전처리 및 Chunking 처리"""

    # 최대 문맥 길이 (gpt-4o-mini 기준: 128K tokens, 안전하게 4K로 제한)
    MAX_CONTEXT_LENGTH = 4000
    CHUNK_SIZE = 1000  # 토큰 기준 약 4000자 = 1000 단어

    @staticmethod
    def clean_text(text: str) -> str:
        """HTML 태그, 불필요한 문자 제거해요"""
        if not text:
            return ""

        # 1. HTML 태그 제거
        text = re.sub(r'<[^>]+>', '', text)

        # 2. URL 제거 (하지만 중요한 보안 정보는 유지할 수 있도록 URL만 제거)
        text = re.sub(r'https?://\S+', '[URL]', text)

        # 3. 이메일 주소 마스킹
        text = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[EMAIL]', text)

        # 4. 특수문자 정리 (한글, 영문, 숫자, 기본 문장 부호만 유지)
        text = re.sub(r'[^\w\s.,!?()\\-㄰-㆏가-힣]', ' ', text)

        # 5. 연속된 공백 제거
        text = re.sub(r'\s+', ' ', text).strip()

        # 6. 광고성 문구 제거
        ad_patterns = [
            r'^\s*광고\s*$',
            r'^\s*스폰서\s*$',
            r'(?i)click here',
            r'(?i)subscribe',
            r'(?i)follow us',
        ]
        for pattern in ad_patterns:
            text = re.sub(pattern, '', text, flags=re.MULTILINE)

        return text

    @staticmethod
    def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = 200) -> List[str]:
        """긴 텍스트를 의미 단위로 쪼개요 (Chunking)

        Args:
            text: 처리할 텍스트
            chunk_size: 청크 크기 (단어 수 기준)
            overlap: 청크 간 중복 단어 수 (문맥 유지)

        Returns:
            청크 리스트
        """
        if not text:
            return []

        # 문장 단위로 분리 (마침표, 물음표, 느낌표 기준)
        sentences = re.split(r'(?<=[.!?])\s+', text)
        chunks = []
        current_chunk = []
        current_word_count = 0

        for sentence in sentences:
            words = sentence.split()
            word_count = len(words)

            # 청크 크기 초과 시 새 청크 시작
            if current_word_count + word_count > chunk_size and current_chunk:
                chunks.append(' '.join(current_chunk))
                # 오버랩 유지
                overlap_words = words[:min(overlap, len(words))]
                current_chunk = overlap_words
                current_word_count = len(overlap_words)

            current_chunk.extend(words)
            current_word_count += word_count

        if current_chunk:
            chunks.append(' '.join(current_chunk))

        logger.info(f"✂️ Chunking 완료: {len(chunks)}개 청크 생성 (청크 크기: {chunk_size}단어)")
        return chunks

    async def preprocess_from_content(self, text: str) -> Dict[str, Any]:
        """웹 페이지 본문에서 전처리된 데이터 추출해요

        Args:
            text: 웹 페이지 본문 또는 기사 내용

        Returns:
            전처리된 데이터 정보
        """
        logger.info("📝 텍스트 전처리 시작...")

        # 1. 텍스트 정제
        cleaned_text = self.clean_text(text)
        logger.info(f"✂️ 정제 완료: {len(text)} → {len(cleaned_text)}자")

        # 2. Chunking (필요시)
        chunks = []
        if len(cleaned_text) > self.MAX_CONTEXT_LENGTH:
            chunks = self.chunk_text(cleaned_text)
            logger.warning(f"⚠️ 길이 초과 ({len(cleaned_text)} > {self.MAX_CONTEXT_LENGTH}), "
                          f"Chunking 적용: {len(chunks)}개 청크")
        else:
            chunks = [cleaned_text]

        return {
            'original_length': len(text),
            'cleaned_length': len(cleaned_text),
            'chunk_count': len(chunks),
            'chunks': chunks,
            'main_content': chunks[0] if chunks else cleaned_text,  # 첫 청크를 주요 내용으로
        }

    async def preprocess_from_url(self, url: str, content: str = None) -> Dict[str, Any]:
        """URL 기반 콘텐츠 추출 및 전처리해요

        Args:
            url: 웹페이지 URL
            content: 이미 추출된 콘텐츠 (선택사항)

        Returns:
            전처리된 데이터 정보
        """
        if not content:
            # URL에서 콘텐츠 추출 (실제 구현 필요)
            logger.warning(f"⚠️ URL 콘텐츠 추출 미구현: {url}")
            return {'error': 'URL content extraction not implemented'}

        result = await self.preprocess_from_content(content)
        result['source_url'] = url

        return result
