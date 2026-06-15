from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import List, Dict, Any
import json
import re
from zoneinfo import ZoneInfo
from src.utils.logger import logger

# Korea/Seoul 시간대
SEOUL_TZ = ZoneInfo("Asia/Seoul")


class BaseCollector(ABC):
    """모든 위협 정보 수집기의 추상 기본 클래스

    각 수집기는 이 클래스를 상속받아 collect() 메서드를
    구현해야 해요.
    """

    def __init__(self, feed_config: dict):
        """Collector를 초기화해요

        Args:
            feed_config: 피드 설정 정보
                - id: 고유 ID
                - feed_name: 피드명
                - feed_url: 수집 대상 URL
                - collection_method: "API" 또는 "CRAWLING"
                - api_key: API Key (선택사항, 복호화된 평문)
        """
        self.feed_id = feed_config.get('id')
        self.feed_name = feed_config.get('feed_name')
        self.feed_url = feed_config.get('feed_url')
        self.collection_method = feed_config.get('collection_method')
        self.feed_config = feed_config  # 전체 설정 저장 (get_api_key()에서 사용)

        logger.info(
            f"🔧 Collector 초기화: {self.__class__.__name__} "
            f"(feed_id={self.feed_id}, feed_name={self.feed_name})"
        )

    def get_api_key(self) -> str:
        """feed_config에서 API Key를 안전하게 가져와요

        이 메서드를 사용해서 API Key를 처리하세요!
        절대 직접 api_key = ... 형태로 변수를 만들지 마세요!

        Returns:
            API Key (없으면 빈 문자열)

        사용 예시:
            api_key = self.get_api_key()
            if api_key:
                headers['Authorization'] = f'Bearer {api_key}'
        """
        return self.feed_config.get('api_key', '').strip()

    @abstractmethod
    async def collect(self) -> List[Dict[str, Any]]:
        """위협 정보를 수집해요

        Returns:
            구조화된 JSON 리스트 (원본 데이터, 전처리 전)

        구현 예시:
            [
                {
                    "title": "새로운 취약점 발견",
                    "url": "https://...",
                    "timestamp": "2026-06-04T10:00:00",
                    "severity": "high"
                },
                ...
            ]
        """
        pass

    async def validate_data(self, data: List[Dict[str, Any]]) -> bool:
        """수집된 데이터의 기본 유효성을 검증해요

        Args:
            data: 검증할 데이터

        Returns:
            유효하면 True, 아니면 False
        """
        if not isinstance(data, list):
            logger.warning(f"⚠️ 데이터 타입이 리스트가 아니어요: {type(data)}")
            return False

        if len(data) == 0:
            logger.warning(f"⚠️ 수집된 데이터가 비어있어요")
            return False

        # 각 항목이 딕셔너리인지 확인해요
        for item in data:
            if not isinstance(item, dict):
                logger.warning(f"⚠️ 항목이 딕셔너리가 아니어요: {type(item)}")
                return False

        return True

    async def collect_with_validation(self) -> tuple[List[Dict[str, Any]], bool]:
        """데이터를 수집하고 유효성을 검증해요

        Returns:
            (수집된 데이터, 유효성) 튜플
        """
        try:
            data = await self.collect()
            is_valid = await self.validate_data(data)
            return data, is_valid
        except Exception as e:
            logger.error(f"❌ {self.__class__.__name__} 수집 중 오류: {str(e)}")
            return [], False

    def analyze_page_for_threats(self, html: str, feed_url: str = None) -> Dict[str, Any]:
        """LLM이 HTML 페이지를 분석해서 위협 정보 추출 전략을 제시해요

        Args:
            html: 분석할 HTML 페이지 (처음 3000자만 사용)
            feed_url: 피드 URL (컨텍스트용)

        Returns:
            {
                'threat_types': ['취약점', '보안뉴스', ...],
                'data_locations': 'CSS 선택자 또는 XPath',
                'extraction_strategy': '추출 방법 설명',
                'sample_data': '추출된 샘플 데이터'
            }
        """
        try:
            from src.agents.base_agent import BaseAgent

            # LLM 분석 에이전트 초기화
            agent = BaseAgent()

            # HTML을 요약본으로 축약 (토큰 절약)
            html_preview = html[:3000] if len(html) > 3000 else html

            prompt = f"""당신은 웹 페이지 분석 전문가예요.
아래 HTML 페이지에서 보안 위협 정보(취약점, CVE, 보안뉴스, 위협 동향 등)를 추출하는 방법을 분석해주세요.

[페이지 정보]
- URL: {feed_url or self.feed_url}
- 피드명: {self.feed_name}

[HTML 미리보기 (처음 3000자)]
```html
{html_preview}
```

[분석 요청]
1. 이 페이지의 실제 HTML 구조 분석:
   - 뉴스/기사/게시물은 어떤 HTML 요소에 포함되어 있나요? (table, div.class, ul>li, article 등)
   - 각 기사의 제목, 링크, 날짜는 어디에 있나요?
   - 테이블이 있다면, 각 열이 무엇을 의미하나요?

2. 가능한 CSS selector 후보 여러 개를 제시해주세요:
   - 첫 번째 선택지: (가장 가능성 높음)
   - 두 번째 선택지: (대체 방법)
   - 세 번째 선택지: (극단적 대체)

3. 정규식으로 기사/게시물 링크를 추출하는 방법:
   - 실제 기사/게시물을 가리키는 href 패턴은 무엇인가요?
   - 제목과 링크를 함께 추출하려면?

[응답 형식]
```json
{{
  "threat_types": ["CVE", "취약점", "보안뉴스", "위협 동향"],
  "page_structure": "페이지 구조에 대한 상세 분석",
  "css_selectors": {{
    "primary": {{
      "container": "실제 사용할 selector",
      "title": "제목 추출 selector",
      "url": "URL 추출 selector",
      "date": "날짜 추출 selector"
    }},
    "fallback": [
      {{
        "container": "대체 selector 1",
        "description": "언제 사용할지"
      }},
      {{
        "container": "대체 selector 2",
        "description": "언제 사용할지"
      }}
    ]
  }},
  "regex_pattern": "href 패턴 정규식",
  "extraction_strategy": "상세한 추출 방법",
  "sample_data": [
    {{
      "title": "실제 기사 제목",
      "url": "https://...",
      "date": "2026-06-06"
    }}
  ]
}}
```

**중요**: 페이지 구조를 정확히 분석하고, 실제로 작동할 가능성이 높은 selector를 제시해주세요."""

            logger.info(f"🔍 LLM이 페이지 구조를 분석 중: {self.feed_url}")

            # LLM 호출
            response = agent.call_llm(prompt, temperature=0.2, max_tokens=1024)

            # JSON 파싱 시도
            try:
                # 마크다운 코드 블록 제거
                import re
                json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
                if json_match:
                    json_str = json_match.group(1)
                else:
                    json_str = response

                analysis = json.loads(json_str)
                logger.info(f"✅ 페이지 분석 완료: {analysis.get('threat_types', [])}")
                return analysis

            except json.JSONDecodeError as e:
                logger.warning(f"⚠️ JSON 파싱 실패: {str(e)}")
                # 기본 분석 결과 반환
                return {
                    'threat_types': ['보안정보'],
                    'html_structure': '미분석',
                    'extraction_strategy': response[:500],
                    'raw_analysis': response
                }

        except Exception as e:
            logger.error(f"❌ 페이지 분석 실패: {str(e)}")
            return {
                'threat_types': [],
                'extraction_strategy': '자동 분석 실패',
                'error': str(e)
            }

    def get_max_collection_items(self) -> int:
        """최초 수집 시 최대 수집 항목 수를 반환해요"""
        return 300

    def get_collection_cutoff_date(self) -> datetime:
        """최초 수집 시 수집 대상의 최대 기간을 반환해요 (3개월 전, Seoul 시간대)"""
        return datetime.now(SEOUL_TZ) - timedelta(days=90)

    def filter_collected_items(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """수집된 항목을 필터링해요

        규칙:
        - 실제 뉴스 기사만 필터링
        - 최대 300개 항목만 수집
        - 최근 3개월 내 생성된 항목만 수집
        """
        if not items:
            return []

        max_items = self.get_max_collection_items()
        cutoff_date = self.get_collection_cutoff_date()

        filtered_items = []

        for item in items:
            # Step 1: 뉴스 기사 유효성 검증
            if not self._is_valid_news_item(item):
                logger.debug(f"⚠️ 필터링됨 (뉴스 기사 아님): {item.get('title', '')[:50]}")
                continue

            # Step 2: 날짜 필드 찾기 (다양한 필드명 지원)
            item_date = self._extract_date(item)

            if item_date:
                # 3개월 이내 항목만 포함
                if item_date >= cutoff_date:
                    filtered_items.append(item)
                else:
                    logger.debug(f"⚠️ 필터링됨 (오래됨): {item.get('title', '')[:50]}")
            else:
                # 날짜가 없으면 포함 (안전장치)
                filtered_items.append(item)

            # 300개 도달 시 멈춤
            if len(filtered_items) >= max_items:
                filtered_items = filtered_items[:max_items]
                break

        logger.info(f"✅ 필터링 완료: {len(items)} → {len(filtered_items)}개 (최대 {max_items}개, 최근 3개월, 뉴스만)")
        return filtered_items

    def _is_valid_news_item(self, item: Dict[str, Any]) -> bool:
        """항목이 실제 뉴스 기사인지 검증해요

        제외되는 항목:
        - 제목이 너무 짧음 (5자 미만)
        - 제목에 icon, 버튼, 로그인, 스폰서 등 포함 (UI 요소)
        - URL이 없음

        필터링 기준 변경:
        - 보안 키워드가 없으면 제외 (단, boannews.com 뉴스는 신뢰하고 포함)
        - 일반 뉴스도 포함 (AI, 기술 관련 등)
        """
        title = item.get('title', '').strip()
        url = item.get('url', '').strip()

        # 필수 필드 확인
        if not title or not url:
            logger.debug(f"⚠️ 필터링 (필드 없음): title='{title[:30]}' url='{url[:30]}'")
            return False

        # 제목 길이 확인 (너무 짧으면 제외)
        if len(title) < 5:
            logger.debug(f"⚠️ 필터링 (제목 극히 짧음 {len(title)}자): '{title}'")
            return False

        # 제외할 키워드들 (icon, 광고, 메뉴 등 - UI 요소만)
        exclude_keywords = [
            'icon', '아이콘', '버튼', '이미지', '사진', '로그인',
            '회원가입', '스폰서', '광고', '배너', '메뉴', '검색',
            '설정', '프로필', '댓글', '좋아요', '공유', '링크',
            '바로가기', '더보기', '접기', '펼치기', '필터', '정렬'
        ]

        title_lower = title.lower()
        for keyword in exclude_keywords:
            if keyword in title_lower:
                logger.debug(f"⚠️ 필터링 (UI 요소 '{keyword}'): '{title[:50]}'")
                return False

        # boannews.com 뉴스는 모두 신뢰 (기술/보안/AI 뉴스 전문)
        if 'boannews.com' in url.lower():
            return True

        # 다른 사이트는 보안 관련 키워드 확인
        security_keywords = [
            'cve', '취약점', '보안', '위협', '침해', '악성', '공격',
            '해킹', '랜섬웨어', '피싱', '이상탐지', '감지',
            '사이버', '정보보호', '보호', '방어', '차단',
            'vuln', 'exploit', 'threat', 'attack', 'malware',
            'ai', 'llm', '머신러닝', '딥러닝', 'gpt'
        ]

        has_security_keyword = any(
            keyword in title_lower for keyword in security_keywords
        )

        if not has_security_keyword:
            logger.debug(f"⚠️ 필터링 (기술 키워드 없음): '{title[:50]}'")
            return False

        return True

    def _extract_date(self, item: Dict[str, Any]) -> datetime:
        """항목에서 날짜를 추출해요

        지원하는 필드:
        - published_at, created_at, date, collected_at
        - timestamp, posted_date, release_date
        """
        date_fields = [
            'published_at', 'created_at', 'date', 'collected_at',
            'timestamp', 'posted_date', 'release_date', 'pub_date'
        ]

        for field in date_fields:
            if field in item:
                date_str = item[field]

                # 문자열이면 파싱 시도
                if isinstance(date_str, str):
                    try:
                        # ISO 형식 (2026-06-06T10:00:00)
                        if 'T' in date_str:
                            date_obj = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                            if date_obj.tzinfo is None:
                                date_obj = date_obj.replace(tzinfo=SEOUL_TZ)
                            else:
                                # UTC인 경우 Seoul로 변환
                                date_obj = date_obj.astimezone(SEOUL_TZ)
                            return date_obj

                        # 날짜만 (2026-06-06)
                        if len(date_str) == 10:
                            return datetime.strptime(date_str, '%Y-%m-%d').replace(tzinfo=SEOUL_TZ)

                        # 한글 날짜 (예: "2026년 6월 6일")
                        korean_match = re.search(r'(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일', date_str)
                        if korean_match:
                            year, month, day = map(int, korean_match.groups())
                            return datetime(year, month, day, tzinfo=SEOUL_TZ)

                    except Exception as e:
                        logger.debug(f"⚠️ 날짜 파싱 실패 ({field}={date_str}): {str(e)}")
                        continue

                # datetime 객체면 Seoul 시간대로 변환
                elif isinstance(date_str, datetime):
                    if date_str.tzinfo is None:
                        date_str = date_str.replace(tzinfo=SEOUL_TZ)
                    else:
                        # 다른 시간대면 Seoul로 변환
                        date_str = date_str.astimezone(SEOUL_TZ)
                    return date_str

        return None
