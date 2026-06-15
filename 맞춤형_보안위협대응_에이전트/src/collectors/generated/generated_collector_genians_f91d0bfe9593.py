import requests
from bs4 import BeautifulSoup
from typing import List, Dict, Any

class BaseCollector:
    def __init__(self, feed_config: dict):
        self.feed_url = feed_config.get('url')

    def filter_collected_items(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        # 필터링 로직을 여기에 구현
        return items  # 기본적으로 필터링 없이 반환

class geniansCollector(BaseCollector):
    """자동 생성된 Collector"""

    def __init__(self, feed_config: dict):
        """Collector 초기화"""
        super().__init__(feed_config)

    async def collect(self) -> List[Dict[str, Any]]:
        """여러 페이지에서 데이터를 크롤링해요"""
        all_items = []
        page = 1
        empty_count = 0

        while len(all_items) < 300 and empty_count < 2:
            try:
                # 페이지 URL 구성 (패턴 분석 필요)
                page_url = f"https://www.genians.co.kr/blog/threat_intelligence?page={page}"

                response = requests.get(page_url, timeout=10)
                response.raise_for_status()
                soup = BeautifulSoup(response.content, 'lxml')

                # 항목 추출 ('div.span4' 선택자)
                items = soup.select('div.span4')

                if not items:
                    empty_count += 1
                else:
                    empty_count = 0
                    for item in items:
                        # 제목 추출 (h2, h3, a 등 실제 구조에 따라)
                        title_elem = item.select_one('h2 a, h3 a, a.title, .title a')
                        if not title_elem:
                            continue

                        title = title_elem.get_text(strip=True)
                        url = title_elem.get('href', '')

                        # 날짜 추출 (.date, .meta-date, time 등)
                        date_elem = item.select_one('.date, .meta-date, time, .published-date')
                        published_at = None
                        if date_elem:
                            published_at = date_elem.get_text(strip=True)

                        if title and url:
                            all_items.append({
                                'title': title,
                                'url': url,
                                'published_at': published_at,
                            })

                page += 1

            except Exception as e:
                return []  # 에러 발생 시 빈 리스트 반환

        return self.filter_collected_items(all_items)

# 사용 예시
if __name__ == "__main__":
    feed_config = {'url': 'https://www.genians.co.kr/blog/threat_intelligence'}
    collector = geniansCollector(feed_config)
    collected_items = collector.collect()
    print(collected_items)