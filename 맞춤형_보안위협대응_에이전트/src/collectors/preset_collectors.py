import asyncio
from typing import List, Dict, Any
from datetime import datetime
from zoneinfo import ZoneInfo
from src.collectors.base_collector import BaseCollector
from src.utils.logger import logger

# Korea/Seoul 시간대
SEOUL_TZ = ZoneInfo("Asia/Seoul")


class FCTICollector(BaseCollector):
    """FCTI 위협정보 API 수집기

    FCTI(Financial Services Information Sharing and Analysis Center)
    의 위협 정보를 API를 통해 수집해요.

    주의: 실제 FCTI API와 인증 방식은 별도 문서 참고
    """

    async def collect(self) -> List[Dict[str, Any]]:
        """FCTI API에서 위협 정보를 수집해요"""
        logger.info(f"🔄 FCTI 위협정보 수집 시작: {self.feed_url}")

        try:
            # 실제 구현은 나중에 API 문서를 기반으로 추가돼요
            # 지금은 샘플 구조만 제시합니다
            import requests

            # FCTI API는 일반적으로 TAXII 형식을 사용해요
            # 실제 요청 방식:
            # headers = {
            #     "Authorization": f"Bearer {api_key}",
            #     "Accept": "application/stix+json;version=2.1"
            # }
            # response = requests.get(self.feed_url, headers=headers, timeout=10)

            # 샘플: 빈 리스트 반환 (실제 API 연결 시 수정)
            logger.warning("⚠️ FCTI API 구현은 아직 완료되지 않았어요")
            return []

        except asyncio.TimeoutError:
            logger.error(f"❌ FCTI 수집 타임아웃 (10초)")
            return []
        except Exception as e:
            logger.error(f"❌ FCTI 수집 실패: {str(e)}")
            return []


class SecurityNewsCrawler(BaseCollector):
    """보안뉴스 크롤러

    보안 관련 뉴스 사이트에서 위협 정보를 크롤링해요.
    LLM이 페이지 구조를 분석해서 동적으로 관련 정보만 추출해요.
    """

    def _extract_with_llm_selectors(self, html: str, analysis: Dict) -> List[Dict[str, Any]]:
        """LLM이 분석한 CSS selector를 사용해서 데이터를 추출해요 (여러 selector 시도)"""
        try:
            import re
            from bs4 import BeautifulSoup

            soup = BeautifulSoup(html, 'html.parser')
            articles = []

            selectors_config = analysis.get('css_selectors', {})

            # 시도할 selector들 모으기
            selector_list = []

            # 1. Primary selector
            if selectors_config.get('primary'):
                selector_list.append(('primary', selectors_config['primary']))

            # 2. Fallback selectors
            for fb in selectors_config.get('fallback', []):
                if isinstance(fb, dict) and fb.get('container'):
                    selector_list.append(('fallback', fb))

            # 각 selector를 차례로 시도
            for selector_type, selector_config in selector_list:
                if isinstance(selector_config, dict):
                    container_selector = selector_config.get('container')
                else:
                    container_selector = selector_config

                if not container_selector:
                    continue

                logger.info(f"시도 중: {selector_type} selector = {container_selector}")

                try:
                    containers = soup.select(container_selector)
                    logger.info(f"발견된 항목: {len(containers)}개")

                    if containers:
                        for container in containers[:50]:
                            try:
                                item = {
                                    'source': self.feed_name,
                                    'collected_at': datetime.now(SEOUL_TZ).isoformat()
                                }

                                # 필드 추출
                                for field in ['title', 'url', 'date', 'severity']:
                                    field_selector = selector_config.get(field) if isinstance(selector_config, dict) else None

                                    if field_selector:
                                        try:
                                            element = container.select_one(field_selector)
                                            if element:
                                                if field == 'url' and element.name == 'a':
                                                    value = element.get('href', '')
                                                else:
                                                    value = element.get_text(strip=True)

                                                if value:
                                                    item[field] = value
                                        except:
                                            continue

                                # 최소 요구사항 확인
                                if item.get('title') and item.get('url'):
                                    articles.append(item)

                            except Exception as e:
                                logger.debug(f"항목 추출 실패: {str(e)}")
                                continue

                        if articles:
                            logger.info(f"✅ {selector_type} selector로 {len(articles)}개 항목 추출 성공")
                            return articles

                except Exception as e:
                    logger.debug(f"selector 시도 실패: {str(e)}")
                    continue

            # 모든 selector 실패 시 정규식으로 링크 추출
            logger.info("모든 selector 실패, 정규식으로 링크 추출 시도")

            regex_pattern = analysis.get('regex_pattern')
            if regex_pattern:
                try:
                    matches = re.finditer(regex_pattern, html)
                    seen = set()

                    for match in matches:
                        href = match.group(1) if match.groups() else match.group(0)

                        # 중복 제거
                        if href in seen:
                            continue
                        seen.add(href)

                        # 절대 URL로 변환
                        if not href.startswith('http'):
                            href = 'https://www.boannews.com' + href if href.startswith('/') else 'https://www.boannews.com/' + href

                        articles.append({
                            'title': href.split('/')[-1][:100],
                            'url': href,
                            'source': self.feed_name,
                            'collected_at': datetime.now(SEOUL_TZ).isoformat()
                        })

                        if len(articles) >= 50:
                            break

                    if articles:
                        logger.info(f"✅ 정규식으로 {len(articles)}개 항목 추출 성공")
                        # 추출된 항목 샘플 로깅 (디버깅용)
                        for i, item in enumerate(articles[:3]):
                            logger.debug(f"  샘플 {i+1}: title='{item.get('title', '')[:50]}' url='{item.get('url', '')[:60]}'")
                        return articles

                except Exception as e:
                    logger.debug(f"정규식 추출 실패: {str(e)}")

            logger.warning("⚠️ 모든 추출 방법 실패")
            return []

        except Exception as e:
            logger.warning(f"⚠️ LLM 선택자 추출 실패: {str(e)}")
            return []

    def _extract_article_content(self, article_url: str, timeout: int = 2) -> str:
        """기사 URL에서 본문 내용(div id="news_content")을 추출해요"""
        try:
            import requests
            from bs4 import BeautifulSoup

            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }

            # Step 1: 기사 URL에 접속
            response = requests.get(article_url, headers=headers, timeout=timeout)
            response.raise_for_status()

            # Step 2: 인코딩 처리
            charset = response.encoding or 'utf-8'
            try:
                html = response.content.decode(charset, errors='replace')
            except:
                html = response.content.decode('utf-8', errors='replace')

            # Step 3: 본문 추출
            soup = BeautifulSoup(html, 'lxml')

            # 우선순위 1: div id="news_content" 찾기
            content_elem = soup.find('div', id='news_content')

            # 폴백: class="news_content" 찾기
            if not content_elem:
                content_elem = soup.find(class_='news_content')

            if content_elem:
                content = content_elem.get_text(separator=' ', strip=True)
                if content and len(content) > 0:
                    logger.debug(f"✅ 본문 추출 성공: {content[:50]}...")
                    return content[:300]
                else:
                    logger.debug(f"⚠️ 본문이 비어있음: {article_url[:60]}")
                    return None
            else:
                logger.debug(f"⚠️ news_content를 찾을 수 없음 (id와 class 모두 검색): {article_url[:60]}")
                return None

        except requests.Timeout:
            logger.debug(f"⚠️ 타임아웃 ({timeout}초): {article_url[:60]}")
            return None
        except Exception as e:
            logger.debug(f"⚠️ 본문 추출 실패: {str(e)}")
            return None

    async def _extract_from_page(self, html: str) -> List[Dict[str, Any]]:
        """한 페이지에서 news_txt 클래스 기반으로 기사를 추출해요 (비동기 본문 추출)"""
        try:
            from bs4 import BeautifulSoup

            try:
                soup = BeautifulSoup(html, 'lxml')
            except:
                soup = BeautifulSoup(html, 'html.parser')

            articles_info = []
            news_titles = soup.find_all(class_='news_txt')
            logger.info(f"📰 발견된 news_txt: {len(news_titles)}개")

            # Step 1: 기사 기본 정보만 추출
            for title_elem in news_titles:
                try:
                    title = title_elem.get_text(strip=True)

                    # 링크 찾기
                    link_elem = title_elem.find_parent('a') or title_elem.find('a')
                    link = None

                    if link_elem:
                        link = link_elem.get('href', '')
                        if not link.startswith('http'):
                            link = 'https://www.boannews.com' + (link if link.startswith('/') else '/' + link)

                    # 발행일 추출
                    parent_row = title_elem.find_parent(['tr', 'div', 'li'])
                    published_date = None

                    if parent_row:
                        writer_elem = parent_row.find(class_='news_writer')
                        if writer_elem:
                            writer_text = writer_elem.get_text(strip=True)
                            parts = writer_text.split('|')
                            if len(parts) > 0:
                                published_date = parts[-1].strip()

                    if title and len(title) > 5 and link:
                        articles_info.append({
                            'title': title[:200],
                            'url': link,
                            'published_at': published_date or datetime.now(SEOUL_TZ).isoformat(),
                            'source': self.feed_name,
                            'collected_at': datetime.now(SEOUL_TZ).isoformat()
                        })

                except Exception as e:
                    logger.debug(f"항목 파싱 실패: {str(e)}")
                    continue

            # Step 2: 모든 기사의 본문을 비동기로 추출 (동시 처리)
            logger.info(f"📖 {len(articles_info)}개 기사의 본문 비동기 추출 중...")
            contents = await self._extract_all_contents_async(
                [article['url'] for article in articles_info]
            )

            # Step 3: 본문과 기본 정보 병합
            articles = []
            for article_info, content in zip(articles_info, contents):
                article_info['content'] = content
                articles.append(article_info)

                # 로깅
                if content:
                    logger.info(f"✅ 추출: {article_info['title'][:50]} | 본문: {len(content)}자")
                else:
                    logger.info(f"⚠️ 추출: {article_info['title'][:50]} | 본문: 없음")

            return articles

        except Exception as e:
            logger.warning(f"페이지 파싱 실패: {str(e)}")
            return []

    async def _extract_all_contents_async(self, urls: List[str]) -> List[str]:
        """여러 기사 URL의 본문을 동기로 추출해요 (스레드풀 사용)"""
        import asyncio
        from concurrent.futures import ThreadPoolExecutor

        # ThreadPoolExecutor로 동기 함수를 비동기로 실행
        loop = asyncio.get_event_loop()

        with ThreadPoolExecutor(max_workers=10) as executor:
            tasks = [
                loop.run_in_executor(executor, self._extract_article_content, url)
                for url in urls
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)

        # 예외를 None으로 처리
        return [None if isinstance(r, Exception) else r for r in results]

    async def collect(self) -> List[Dict[str, Any]]:
        """보안뉴스 사이트에서 여러 페이지를 크롤링해요 (페이지네이션 + 본문 추출)"""
        logger.info(f"🔄 보안뉴스 크롤링 시작: {self.feed_url}")

        try:
            import requests

            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }

            all_articles = []
            max_items = self.get_max_collection_items()  # 300개
            page = 1
            empty_page_count = 0

            while len(all_articles) < max_items and empty_page_count < 2:
                # 페이지 URL 생성
                page_url = f"{self.feed_url}?page={page}"
                logger.info(f"📄 페이지 {page} 크롤링 중...")

                try:
                    response = requests.get(page_url, headers=headers, timeout=10)
                    response.raise_for_status()

                    # 인코딩 자동 감지
                    charset = 'utf-8'
                    content_type = response.headers.get('content-type', '')
                    if 'charset=' in content_type:
                        charset = content_type.split('charset=')[-1].split(';')[0].strip()
                    elif response.encoding:
                        charset = response.encoding

                    try:
                        html = response.content.decode(charset, errors='replace')
                    except:
                        html = response.content.decode('utf-8', errors='replace')

                    # 이 페이지에서 기사 추출 (비동기)
                    page_articles = await self._extract_from_page(html)

                    if not page_articles:
                        empty_page_count += 1
                        logger.info(f"⚠️ 페이지 {page}: 기사 없음 ({empty_page_count}/2)")
                    else:
                        empty_page_count = 0
                        all_articles.extend(page_articles)
                        logger.info(f"✅ 페이지 {page}: {len(page_articles)}개 추출 (총 {len(all_articles)}개)")

                    page += 1

                except Exception as e:
                    logger.warning(f"페이지 {page} 크롤링 실패: {str(e)}")
                    empty_page_count += 1
                    page += 1

            logger.info(f"✅ 보안뉴스 크롤링 완료: {len(all_articles)}개 수집 (필터링 전)")

            # 최대 개수까지만 유지
            all_articles = all_articles[:max_items]

            # 필터링 적용: 최대 300개 + 최근 3개월
            all_articles = self.filter_collected_items(all_articles)

            return all_articles

        except asyncio.TimeoutError:
            logger.error(f"❌ 보안뉴스 크롤링 타임아웃 (10초)")
            return []
        except Exception as e:
            logger.error(f"❌ 보안뉴스 크롤링 실패: {str(e)}")
            return []


class GenericAPICrawler(BaseCollector):
    """범용 API 수집기

    사용자가 설정한 URL의 API를 통해 데이터를 수집해요.
    JSON 응답을 예상합니다.
    """

    async def collect(self) -> List[Dict[str, Any]]:
        """범용 API에서 데이터를 수집해요"""
        logger.info(f"🔄 범용 API 수집: {self.feed_url}")

        try:
            import requests

            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }

            # API 요청
            response = requests.get(self.feed_url, headers=headers, timeout=10)
            response.raise_for_status()

            data = response.json()
            items = []

            # 응답이 리스트인지 확인해요
            if isinstance(data, list):
                items = data
            elif isinstance(data, dict):
                # 응답이 딕셔너리인 경우, 'data', 'items', 'results' 키를 찾아요
                for key in ['data', 'items', 'results', 'threats', 'vulnerabilities']:
                    if key in data and isinstance(data[key], list):
                        items = data[key]
                        break

                # 찾지 못하면 전체 응답을 리스트로 변환해요
                if not items:
                    items = [data]
            else:
                logger.warning(f"⚠️ 예상치 못한 응답 형식: {type(data)}")
                return []

            logger.info(f"✅ 범용 API 수집: {len(items)}개 (필터링 전)")

            # 필터링 적용: 최대 300개 + 최근 3개월
            items = self.filter_collected_items(items)

            return items

        except asyncio.TimeoutError:
            logger.error(f"❌ 범용 API 수집 타임아웃 (10초)")
            return []
        except Exception as e:
            logger.error(f"❌ 범용 API 수집 실패: {str(e)}")
            return []


class KRCERTCollector(BaseCollector):
    """KRCERT 취약점 공지 크롤러

    https://knvd.krcert.or.kr/info/vuln/notice 에서
    취약점 공지 정보를 크롤링해요

    페이지네이션 지원: ?page=1, 2, 3... 으로 여러 페이지 수집
    최대 300개 수집, 연속 2개 빈 페이지 시 중단
    """

    async def _fetch_page(self, page: int) -> List[Dict[str, Any]]:
        """특정 페이지에서 취약점 공지를 크롤링해요"""
        import requests
        from bs4 import BeautifulSoup

        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)'
        }

        # 페이지 파라미터 추가
        page_url = f"{self.feed_url}?page={page}" if '?' not in self.feed_url else f"{self.feed_url}&page={page}"

        try:
            response = requests.get(page_url, headers=headers, timeout=10)
            response.raise_for_status()

            # 인코딩 자동 감지 및 처리
            charset = 'utf-8'
            content_type = response.headers.get('content-type', '')

            if 'charset=' in content_type:
                charset = content_type.split('charset=')[-1].split(';')[0].strip()
            elif response.encoding:
                charset = response.encoding

            # 바이너리를 문자열로 변환
            try:
                html = response.content.decode(charset, errors='replace')
            except:
                html = response.content.decode('utf-8', errors='replace')

            vulnerabilities = []

            # BeautifulSoup으로 테이블 파싱
            try:
                # lxml 파서 사용 (한글 처리 더 잘함), 없으면 html.parser 사용
                try:
                    soup = BeautifulSoup(html, 'lxml')
                except:
                    soup = BeautifulSoup(html, 'html.parser')

                # 테이블 찾기
                tables = soup.find_all('table')

                for table in tables:
                    rows = table.find_all('tr')

                    # 헤더 행 건너뛰기
                    for row in rows[1:]:
                        cols = row.find_all(['td', 'th'])
                        if len(cols) >= 2:
                            try:
                                # 일반적인 구조: [번호, 제목, 심각도, 공개일, ...]
                                vuln_no = cols[0].get_text(strip=True)
                                title = cols[1].get_text(strip=True)

                                # 링크 추출 (있으면)
                                link_elem = cols[1].find('a')
                                link = link_elem.get('href') if link_elem else None
                                if link and not link.startswith('http'):
                                    link = 'https://knvd.krcert.or.kr' + link

                                severity = cols[2].get_text(strip=True) if len(cols) > 2 else 'Unknown'

                                # class="date"에서 발행일 추출
                                pub_date = None
                                date_elem = row.find(class_='date')
                                if date_elem:
                                    pub_date = date_elem.get_text(strip=True)
                                elif len(cols) > 3:
                                    # 폴백: 4번째 열에서 추출
                                    pub_date = cols[3].get_text(strip=True)

                                if title:
                                    vuln_item = {
                                        'vuln_no': vuln_no,
                                        'title': title,
                                        'severity': severity,
                                        'published_date': pub_date,
                                        'url': link or self.feed_url,
                                        'source': 'KRCERT',
                                        'collected_at': datetime.now(SEOUL_TZ).isoformat()
                                    }
                                    vulnerabilities.append(vuln_item)
                            except Exception as e:
                                logger.debug(f"행 처리 중 오류: {str(e)}")
                                continue

            except Exception as e:
                logger.debug(f"테이블 파싱 실패 (페이지 {page}): {str(e)}")

            return vulnerabilities

        except Exception as e:
            logger.debug(f"페이지 {page} 수집 실패: {str(e)}")
            return []

    async def collect(self) -> List[Dict[str, Any]]:
        """KRCERT 취약점 공지를 여러 페이지에서 크롤링해요"""
        logger.info(f"🔄 KRCERT 취약점 공지 수집 시작 (다중 페이지): {self.feed_url}")

        all_vulnerabilities = []
        empty_page_count = 0
        page = 1
        max_items = 300

        try:
            while len(all_vulnerabilities) < max_items and empty_page_count < 2:
                logger.info(f"📄 KRCERT 페이지 {page} 수집 중...")

                page_data = await self._fetch_page(page)

                if not page_data:
                    empty_page_count += 1
                    logger.warning(f"⚠️ 페이지 {page}: 데이터 없음 ({empty_page_count}/2)")
                else:
                    empty_page_count = 0
                    all_vulnerabilities.extend(page_data)
                    logger.info(f"✅ 페이지 {page}: {len(page_data)}개 항목 수집 (누계: {len(all_vulnerabilities)}/{max_items})")

                    # 샘플 로깅 (첫 번째 항목)
                    if page_data:
                        first_item = page_data[0]
                        logger.debug(f"   샘플: {first_item.get('title', 'N/A')[:50]}... "
                                   f"(발행일: {first_item.get('published_date', 'N/A')})")

                # 최대 300개 도달 시 중단
                if len(all_vulnerabilities) >= max_items:
                    logger.info(f"🛑 최대 {max_items}개 도달, 수집 종료")
                    break

                page += 1

            logger.info(f"✅ KRCERT 수집 완료: 총 {len(all_vulnerabilities)}개 항목 수집 (필터링 전)")

            # 최대 300개 + 필터링 적용 (중복 제거, 날짜 필터링 등)
            filtered_vulnerabilities = self.filter_collected_items(all_vulnerabilities)
            logger.info(f"✅ 필터링 완료: {len(filtered_vulnerabilities)}개 항목 (최대 300개, 3개월 이내)")

            return filtered_vulnerabilities

        except Exception as e:
            logger.error(f"❌ KRCERT 수집 실패: {str(e)}")
            return all_vulnerabilities
