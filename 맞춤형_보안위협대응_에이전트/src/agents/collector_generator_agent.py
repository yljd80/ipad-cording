import asyncio
from src.agents.base_agent import BaseAgent
from src.utils.logger import logger


class CollectorGeneratorAgent(BaseAgent):
    """피드 정보 기반 Collector 동적 생성 Agent ⭐

    사용자가 입력한 피드 정보를 분석하여 맞춤형 Collector 클래스를
    자동으로 생성해요. LLM(gpt-4o-mini)이 피드 구조를 분석하고
    최적의 수집 코드를 생성합니다.
    """

    async def generate_collector_code(self, feed_config: dict) -> str:
        """피드 설정을 기반으로 Collector 클래스 코드를 생성해요

        Args:
            feed_config: 피드 설정 정보
                - feed_name: 피드명
                - feed_url: 웹 URL
                - collection_method: "API" 또는 "CRAWLING"

        Returns:
            생성된 Collector 클래스의 Python 코드 문자열
        """

        feed_name = feed_config.get('feed_name', '').replace(' ', '')
        feed_url = feed_config.get('feed_url', '')
        collection_method = feed_config.get('collection_method', 'CRAWLING').upper()

        logger.info(f"📝 프롬프트 구성: feed_name={feed_name}, method={collection_method}")

        if collection_method == 'CRAWLING':
            # CRAWLING: 페이지 구조 분석 필요
            page_analysis = await self._analyze_page_structure(feed_url)
            prompt = self._build_crawling_prompt(feed_name, feed_url, page_analysis)
        else:
            # API: API 가이드 문서 기반 (페이지 분석 불필요)
            api_guide = feed_config.get('integration_guide', '')
            prompt = self._build_api_prompt(feed_name, feed_url, api_guide)

        logger.info(f"🔄 '{feed_name}' Collector 코드 생성 중...")

        # LLM 호출
        try:
            logger.info(f"📝 프롬프트 구성 완료. LLM 호출 중...")
            collector_code = self.call_llm(prompt, temperature=0.3, max_tokens=2048)
            logger.info(f"✅ LLM 응답 받음")

            # 마크다운 포맷 제거 (```python ... ```)
            collector_code = self._extract_code_from_markdown(collector_code)

            logger.info(f"✅ '{feed_name}' Collector 코드가 생성되었어요")
            return collector_code
        except Exception as e:
            import traceback
            logger.error(f"❌ '{feed_name}' Collector 코드 생성 실패: {str(e)}")
            logger.error(f"❌ Traceback:\n{traceback.format_exc()}")
            raise

    async def _analyze_page_structure(self, feed_url: str) -> dict:
        """실제 페이지에서 HTML 구조를 분석해요"""
        try:
            import requests
            from bs4 import BeautifulSoup

            logger.info(f"🔍 페이지 구조 분석: {feed_url}")

            response = requests.get(feed_url, timeout=10)
            soup = BeautifulSoup(response.content, 'lxml')

            # 모든 클래스 추출
            all_classes = set()
            for element in soup.find_all(True):
                classes = element.get('class', [])
                if classes:
                    all_classes.update(classes)

            # 가능한 항목 컨테이너 찾기
            possible_containers = {
                'div.span4': len(soup.select('div.span4')),
                'article': len(soup.select('article')),
                'div.post': len(soup.select('div.post')),
                'div.item': len(soup.select('div.item')),
                'li.post': len(soup.select('li.post')),
                '.blog-item': len(soup.select('.blog-item')),
                '.blog-listing': len(soup.select('.blog-listing')),
                '.post-item': len(soup.select('.post-item')),
            }

            # 가장 많은 항목을 가진 선택자 찾기
            best_selector = max(possible_containers.items(), key=lambda x: x[1])

            logger.info(f"✅ 페이지 분석 완료: {best_selector[0]} ({best_selector[1]}개 항목)")

            return {
                'all_classes': list(all_classes)[:20],
                'best_container': best_selector[0],
                'item_count': best_selector[1],
            }

        except Exception as e:
            logger.warning(f"⚠️ 페이지 분석 실패: {str(e)}")
            return {}

    def _build_crawling_prompt(self, feed_name: str, feed_url: str, page_analysis: dict) -> str:
        """CRAWLING 방식용 프롬프트 작성"""
        best_container = page_analysis.get('best_container', 'div.item')
        item_count = page_analysis.get('item_count', 0)

        prompt_text = f"""당신은 Python 크롤링 전문가예요.

[작업]
이 웹사이트에서 뉴스/기사를 크롤링하는 BaseCollector 클래스를 작성해주세요.

[페이지 정보]
- 피드명: {feed_name}
- URL: {feed_url}
- 페이지 분석: 항목 컨테이너는 '{best_container}' 선택자로 약 {item_count}개 항목 발견

[필수 구현]
1. import requests, BeautifulSoup 포함
2. async def collect() 메서드 구현
3. 페이지네이션 지원 (최대 300개, 연속 2개 빈 페이지 시 중단)
4. 각 항목에서 추출할 데이터:
   - title: 기사 제목
   - url: 링크 주소
   - published_at: 발행 날짜 (형식: YYYY-MM-DD)
5. filter_collected_items() 메서드로 필터링 후 반환

[구현 규칙]
- API Key 절대 사용 금지
- 모든 변수는 collect() 메서드 내부에서만 선언
- requests.get()으로만 데이터 다운로드
- BeautifulSoup으로 파싱
- CSS select() 메서드로 요소 추출
- self.filter_collected_items(items) 반드시 호출
- 에러 발생 시 빈 리스트 반환

[페이지네이션 패턴]
일반적으로: ?page=1, ?page=2, ?p=1, ?p=2 등
또는: /page/1, /page/2 등
URL을 보고 패턴 파악해서 구현하세요.

[코드 작성 시작]
다음의 구조를 따라 완전한 Python 코드를 작성해주세요:
클래스명은 반드시 {feed_name}Collector (대문자로 시작)여야 해요!

```python
import requests
from bs4 import BeautifulSoup
from src.collectors.base_collector import BaseCollector
from typing import List, Dict, Any

class {feed_name}Collector(BaseCollector):
    \"\"\"자동 생성된 Collector\"\"\"

    def __init__(self, feed_config: dict):
        \"\"\"Collector 초기화\"\"\"
        super().__init__(feed_config)

    async def collect(self) -> List[Dict[str, Any]]:
        \"\"\"여러 페이지에서 데이터를 크롤링해요\"\"\"
        all_items = []
        page = 1
        empty_count = 0

        while len(all_items) < 300 and empty_count < 2:
            try:
                # 페이지 URL 구성 (패턴 분석 필요)
                page_url = f"{{self.feed_url}}?page={{page}}"  # 실제 패턴으로 수정

                response = requests.get(page_url, timeout=10)
                response.raise_for_status()
                soup = BeautifulSoup(response.content, 'lxml')

                # 항목 추출 ('{best_container}' 선택자)
                items = soup.select('{best_container}')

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
                            all_items.append({{
                                'title': title,
                                'url': url,
                                'published_at': published_at,
                            }})

                page += 1

            except Exception as e:
                break

        return self.filter_collected_items(all_items)
```

[중요 주의사항]
- 클래스명은 반드시 '{feed_name}Collector'여야 해요
- HTML 구조는 실제 페이지를 기준으로 CSS 선택자를 조정하세요
- 페이지네이션 URL 패턴도 실제 사이트에 맞게 수정하세요
- 코드는 바로 실행 가능한 완전한 코드여야 해요"""

        return prompt_text

    def _build_api_prompt(self, feed_name: str, feed_url: str, api_guide: str = "") -> str:
        """API 방식용 프롬프트 작성"""

        # API 가이드가 있으면 포함
        guide_section = ""
        if api_guide and api_guide.strip():
            guide_section = f"""
[API 가이드 문서]
{api_guide[:1000]}
"""

        prompt_text = f"""당신은 REST API 통합 전문가예요.

[작업]
이 API에서 위협 정보를 수집하는 BaseCollector 클래스를 작성해주세요.

[정보]
- 피드명: {feed_name}
- API 엔드포인트: {feed_url}{guide_section}

[필수 구현]
1. import requests 포함
2. __init__(self, feed_config: dict) 메서드 구현
   - super().__init__(feed_config) 호출 필수
3. async def collect(self) -> List[Dict[str, Any]] 메서드 구현
4. self.get_api_key()로 API 인증키 획득
5. requests.get() 또는 requests.post()로 API 호출
6. response.json()으로 응답 파싱
7. 각 항목에서 추출:
   - title: 항목 제목
   - url: 링크
   - published_at: 발행 날짜 (YYYY-MM-DD 형식)
8. self.filter_collected_items(items)로 필터링
9. 최대 300개 항목 수집
10. 에러 시 빈 리스트 반환

[금지 사항]
- API Key를 절대 직접 선언하지 마세요: api_key = "xxx"
- self.feed_config.get('api_key') 직접 호출 금지
- 메서드 밖에서의 변수 선언 금지
- collect() 메서드 외부에서 requests 호출 금지

[인증 방식]
API 가이드 문서를 참고하여:
- Bearer Token: headers = {{"Authorization": f"Bearer {{api_key}}"}}
- API Key 파라미터: params = {{"api_key": api_key}}
- API Key 헤더: headers = {{"X-API-Key": api_key}}

[코드 템플릿]
```python
import requests
from src.collectors.base_collector import BaseCollector
from typing import List, Dict, Any

class {feed_name}Collector(BaseCollector):
    \"\"\"자동 생성된 API Collector\"\"\"

    def __init__(self, feed_config: dict):
        super().__init__(feed_config)

    async def collect(self) -> List[Dict[str, Any]]:
        \"\"\"API에서 위협 정보를 수집해요\"\"\"
        all_items = []

        try:
            # API 인증키 획득
            api_key = self.get_api_key()

            # API 요청 (인증 방식은 문서 참고)
            headers = {{"Authorization": f"Bearer {{api_key}}"}}  # 문서에 따라 수정
            params = {{"limit": 100, "offset": 0}}

            response = requests.get(
                self.feed_url,
                headers=headers,
                params=params,
                timeout=10
            )
            response.raise_for_status()

            data = response.json()

            # 응답 구조에 따라 파싱 (items, results, data 등)
            items = data.get("items", []) or data.get("results", []) or data.get("data", [])

            for item in items:
                title = item.get("title") or item.get("name") or item.get("summary")
                url = item.get("url") or item.get("link") or item.get("href")
                date = item.get("published_at") or item.get("created_at") or item.get("date")

                if title and url:
                    all_items.append({{
                        "title": title,
                        "url": url,
                        "published_at": date,
                    }})

        except Exception as e:
            return []

        return self.filter_collected_items(all_items)
```

[중요]
- 클래스명은 반드시 {feed_name}Collector여야 해요 (대문자 시작)
- API 응답 구조는 문서를 보고 실제 필드명으로 수정하세요
- 인증 방식도 문서 기준으로 구현하세요
- 완전하고 실행 가능한 코드를 작성해주세요"""

        return prompt_text

    def _extract_code_from_markdown(self, text: str) -> str:
        """마크다운 포맷 코드 블록에서 순수 Python 코드를 추출해요"""
        import re

        # 다양한 마크다운 형식 제거
        code = text

        # 1. ```python ... ``` 형식
        match = re.search(r'```python\s*(.*?)\s*```', code, re.DOTALL)
        if match:
            code = match.group(1)
        else:
            # 2. ``` ... ``` 형식 (언어 없음)
            match = re.search(r'```\s*(.*?)\s*```', code, re.DOTALL)
            if match:
                code = match.group(1)

        # 3. 앞/뒤 공백 제거
        code = code.strip()

        # 4. 특수 따옴표 정규화 (스마트 따옴표 → 일반 따옴표)
        code = code.replace('"', '"').replace('"', '"')
        code = code.replace(''', "'").replace(''', "'")

        # 5. 클래스명 정규화 (하이픈, 점 등 특수문자 제거)
        # class XYZ-ABCollector( → class XYZAB_Collector(
        code = re.sub(
            r'class ([A-Za-z0-9\-\.]+)Collector\(',
            lambda m: f'class {m.group(1).replace("-", "").replace(".", "_")}Collector(',
            code
        )

        logger.debug(f"📝 추출된 코드 (처음 100자): {code[:100]}")

        return code

    def _get_collector_cache_file(self, feed_url: str, feed_name: str) -> str:
        """피드 URL 기반 캐시 파일명을 생성해요 (안정적인 해시 사용)"""
        import hashlib
        import os

        # URL을 기반으로 안정적인 해시 생성 (코드 내용이 아닌 URL 기반)
        url_hash = hashlib.sha256(feed_url.encode()).hexdigest()[:12]
        generated_dir = "src/collectors/generated"
        os.makedirs(generated_dir, exist_ok=True)

        cache_file = os.path.join(generated_dir, f"generated_collector_{feed_name}_{url_hash}.py")
        return cache_file

    def _load_cached_collector_code(self, cache_file: str) -> str:
        """캐시된 Collector 코드를 불러와요"""
        import os

        if os.path.exists(cache_file):
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    code = f.read()
                logger.info(f"✅ 캐시된 Collector 코드 재사용: {cache_file}")
                return code
            except Exception as e:
                logger.warning(f"⚠️ 캐시 파일 읽기 실패: {str(e)}")
                return None
        return None

    def _save_collector_code(self, cache_file: str, code: str):
        """생성된 Collector 코드를 캐시에 저장해요"""
        try:
            with open(cache_file, 'w', encoding='utf-8') as f:
                f.write(code)
            logger.info(f"💾 생성 코드 캐시 저장: {cache_file}")
        except Exception as e:
            logger.warning(f"⚠️ 캐시 파일 저장 실패: {str(e)}")

    async def create_collector_instance(self, feed_config: dict):
        """피드 설정을 기반으로 실제 Collector 인스턴스를 생성해요

        우선순위:
        1. preset_collectors에서 매칭되는 Collector 찾기
        2. 캐시된 Collector 코드 재사용
        3. 없으면 LLM이 새로 생성

        Args:
            feed_config: 피드 설정 정보

        Returns:
            생성된 Collector 인스턴스

        Raises:
            ValueError: 클래스 생성 실패 시
        """

        feed_id = feed_config.get('id')
        feed_name = feed_config.get('feed_name', '').replace(' ', '')
        feed_url = feed_config.get('feed_url', '')
        class_name = f"{feed_name}Collector"

        logger.info(f"🔨 Collector 인스턴스 생성: {class_name}")

        try:
            # Step 1: preset_collectors에서 먼저 찾아보기
            preset_collector = self._find_preset_collector(feed_name, feed_url, feed_config)
            if preset_collector:
                logger.info(f"✅ Preset Collector 발견: {preset_collector.__class__.__name__}")
                from src.collectors import register_collector
                register_collector(feed_id, preset_collector)
                logger.info(f"✅ Collector가 레지스트리에 등록되었어요: {feed_id}")
                return preset_collector

            # Step 2: 캐시된 Collector 코드 확인
            cache_file = self._get_collector_cache_file(feed_url, feed_name)
            cached_code = self._load_cached_collector_code(cache_file)

            collector_code = None
            if cached_code:
                logger.info(f"🔄 기존 캐시 사용")
                collector_code = cached_code
            else:
                # Step 3: 캐시에 없으면 LLM으로 새로 생성
                logger.info(f"📝 캐시 없음, LLM으로 새로 생성 시작")
                logger.info(f"📋 feed_config 내용: {feed_config}")
                logger.info(f"📋 collection_method: {feed_config.get('collection_method')}")
                logger.info(f"📋 api_key in feed_config: {'api_key' in feed_config}")
                try:
                    collector_code = await self.generate_collector_code(feed_config)
                    # 생성된 코드를 캐시에 저장
                    self._save_collector_code(cache_file, collector_code)
                except Exception as e:
                    logger.error(f"❌ generate_collector_code 실패: {str(e)}")
                    raise

            # Step 4: 생성된 코드를 런타임에 실행해요
            logger.info(f"🔨 Collector 코드 실행 중...")
            logger.info(f"📝 실행할 코드 전체:\n{collector_code}")

            # 디버깅: 코드 검증
            try:
                code_lines = collector_code.split('\n')
                api_key_lines = [i for i, line in enumerate(code_lines) if 'api_key' in line.lower()]
                if api_key_lines:
                    logger.info(f"📍 api_key 참조 위치들: {api_key_lines}")
                    for line_no in api_key_lines[:5]:
                        logger.info(f"   라인 {line_no}: {code_lines[line_no][:100]}")
            except Exception as debug_e:
                logger.warning(f"⚠️ 디버깅 로깅 실패: {str(debug_e)}")

            # exec()에 필요한 모든 imports를 namespace에 추가해요
            import requests
            from bs4 import BeautifulSoup
            from src.collectors.base_collector import BaseCollector

            namespace = {
                'BaseCollector': BaseCollector,
                'requests': requests,
                'BeautifulSoup': BeautifulSoup,
                'asyncio': asyncio,
            }
            # Step 5: 코드 검증 및 수정해요
            # api_key 관련 에러를 사전에 방지하기 위해, "api_key =" 같은 직접 변수 선언을 감지하고 수정
            import re

            # CRAWLING 방식이면 API Key 관련 코드 제거
            collection_method = feed_config.get('collection_method', '').upper()
            if collection_method == 'CRAWLING':
                logger.info(f"🔍 CRAWLING 방식 감지: API Key 관련 코드 적극 제거 중...")

                # 정규식으로 더 적극적으로 api_key 관련 코드 제거
                import re

                # 1. api_key = ... 패턴 제거 (모든 형태)
                collector_code = re.sub(
                    r'^\s*api_key\s*=\s*[^\n]*$',
                    '',
                    collector_code,
                    flags=re.MULTILINE | re.IGNORECASE
                )
                logger.debug(f"  [1] api_key 변수 선언 제거")

                # 2. Authorization 헤더 추가 라인 제거
                collector_code = re.sub(
                    r'^\s*headers\[.authorization.\]\s*=\s*[^\n]*$',
                    '',
                    collector_code,
                    flags=re.MULTILINE | re.IGNORECASE
                )
                logger.debug(f"  [2] Authorization 헤더 설정 제거")

                # 3. X-API-Key 헤더 제거
                collector_code = re.sub(
                    r'^\s*headers\[.x-api-key.\]\s*=\s*[^\n]*$',
                    '',
                    collector_code,
                    flags=re.MULTILINE | re.IGNORECASE
                )
                logger.debug(f"  [3] X-API-Key 헤더 설정 제거")

                # 4. 빈 줄 정리
                collector_code = re.sub(r'\n\s*\n\s*\n', '\n\n', collector_code)

                logger.info(f"✅ API Key 관련 코드 완전 제거 완료")

            elif "api_key =" in collector_code:
                logger.warning(f"⚠️ LLM이 직접 api_key 변수를 선언했어요. 자동으로 수정 중...")
                # API 방식: 모든 "api_key =" 를 찾아서 get_api_key() 호출로 수정
                lines = collector_code.split('\n')
                new_lines = []
                for line in lines:
                    if 'api_key =' in line and 'self.get_api_key()' not in line:
                        # get_api_key() 메서드로 수정
                        indent = len(line) - len(line.lstrip())
                        new_lines.append(' ' * indent + 'api_key = self.get_api_key()')
                    else:
                        new_lines.append(line)
                collector_code = '\n'.join(new_lines)
                logger.info(f"✅ 코드 수정 완료")

            try:
                exec(collector_code, namespace)
                logger.info(f"✅ 생성된 코드가 실행되었어요")
            except SyntaxError as e:
                logger.error(f"❌ 문법 오류 (라인 {e.lineno}): {e.msg}")
                logger.error(f"❌ 오류 라인: {e.text}")
                # 전체 코드 로깅 (디버깅용)
                logger.error(f"❌ 전체 코드:\n{collector_code}")
                raise ValueError(f"코드 생성 실패: 라인 {e.lineno} - {e.msg}")
            except Exception as e:
                logger.error(f"❌ 실행 오류: {str(e)}")
                # 전체 생성 코드를 로깅해요 (디버깅용)
                logger.error(f"❌ 생성된 코드 (전체):\n{collector_code}")
                raise ValueError(f"코드 실행 실패: {str(e)}")

            # Step 4: 생성된 클래스를 찾아 인스턴스 생성
            if class_name not in namespace:
                available_classes = [k for k in namespace.keys() if 'Collector' in k]
                logger.error(f"❌ 클래스 '{class_name}' 찾기 실패")
                logger.error(f"📋 사용 가능한 클래스: {available_classes}")
                logger.error(f"📋 네임스페이스 키: {list(namespace.keys())}")
                raise ValueError(
                    f"생성된 Collector 클래스 '{class_name}'을 찾을 수 없어요. "
                    f"이용 가능한 클래스: {available_classes}"
                )

            collector_class = namespace[class_name]
            collector_instance = collector_class(feed_config)
            logger.info(f"✅ Collector 인스턴스가 생성되었어요: {class_name}")

            # Step 5: 레지스트리에 등록해요
            from src.collectors import register_collector
            register_collector(feed_id, collector_instance)
            logger.info(f"✅ Collector가 레지스트리에 등록되었어요: {feed_id}")

            return collector_instance

        except ValueError as e:
            logger.error(f"❌ Collector 인스턴스 생성 실패: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"❌ Collector 생성 중 예상치 못한 오류: {str(e)}")
            raise

    def _find_preset_collector(self, feed_name: str, feed_url: str, feed_config: dict):
        """preset_collectors에서 매칭되는 Collector를 찾아요

        매칭 규칙:
        1. 피드명(feed_name)으로 클래스명 매칭 (예: "KRCERT" → KRCERTCollector)
        2. 피드 URL로 매칭 (예: "knvd.krcert" → KRCERTCollector)

        Returns:
            매칭되는 Collector 인스턴스, 없으면 None
        """
        try:
            from src.collectors.preset_collectors import (
                FCTICollector,
                SecurityNewsCrawler,
                KRCERTCollector,
                GenericAPICrawler
            )

            preset_classes = [
                FCTICollector,
                SecurityNewsCrawler,
                KRCERTCollector,
                GenericAPICrawler
            ]

            # 규칙 1: 피드명으로 매칭 (예: "KRCERT" → KRCERTCollector)
            feed_name_upper = feed_name.upper().replace(' ', '')
            for collector_class in preset_classes:
                class_short_name = collector_class.__name__.replace('Collector', '').upper()
                if feed_name_upper == class_short_name:
                    logger.info(f"✅ 피드명 매칭 성공: {feed_name} → {collector_class.__name__}")
                    return collector_class(feed_config)

            # 규칙 2: URL에 포함된 도메인으로 매칭
            feed_url_lower = feed_url.lower()

            domain_mappings = {
                'krcert': KRCERTCollector,
                'knvd': KRCERTCollector,
                'fcti': FCTICollector,
                'news': SecurityNewsCrawler,
            }

            for domain, collector_class in domain_mappings.items():
                if domain in feed_url_lower:
                    logger.info(f"✅ URL 매칭 성공: {feed_url} → {collector_class.__name__}")
                    return collector_class(feed_config)

            logger.info(f"⚠️ Preset에서 매칭되는 Collector 없음: {feed_name}")
            return None

        except ImportError as e:
            logger.warning(f"⚠️ preset_collectors 임포트 실패: {str(e)}")
            return None
        except Exception as e:
            logger.warning(f"⚠️ Preset Collector 검색 중 오류: {str(e)}")
            return None

    async def regenerate_collector(self, feed_id: str, feed_config: dict):
        """기존 Collector를 새로 생성해요 (피드 업데이트 시)

        Args:
            feed_id: 피드 ID
            feed_config: 업데이트된 피드 설정
        """

        logger.info(f"🔄 기존 Collector 재생성: {feed_id}")

        try:
            # 기존 Collector 제거
            from src.collectors import unregister_collector
            unregister_collector(feed_id)

            # 새 Collector 생성
            await self.create_collector_instance(feed_config)

            logger.info(f"✅ Collector가 재생성되었어요: {feed_id}")

        except Exception as e:
            logger.error(f"❌ Collector 재생성 실패: {str(e)}")
            raise
