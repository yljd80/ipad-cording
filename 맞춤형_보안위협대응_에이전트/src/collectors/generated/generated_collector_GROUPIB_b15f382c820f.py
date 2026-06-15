import requests
from src.collectors.base_collector import BaseCollector
from typing import List, Dict, Any

class GROUPIBCollector(BaseCollector):
    """자동 생성된 API Collector"""

    def __init__(self, feed_config: dict):
        super().__init__(feed_config)

    async def collect(self) -> List[Dict[str, Any]]:
        """API에서 위협 정보를 수집해요"""
        all_items = []

        try:
            # API 인증키 획득
            api_key = self.get_api_key()

            # API 요청 (Bearer Token 방식 사용)
            headers = {"Authorization": f"Bearer {api_key}"}
            params = {"limit": 300, "offset": 0}

            response = requests.get(
                "https://tap.group-ib.com/api/taxii/v2.1/collections/attacks__phishing_group/objects/",
                headers=headers,
                params=params,
                timeout=10
            )
            response.raise_for_status()

            data = response.json()

            # 응답 구조에 따라 파싱
            items = data.get("objects", [])

            for item in items:
                title = item.get("name")  # 실제 필드명에 맞게 수정
                url = item.get("url")  # 실제 필드명에 맞게 수정
                date = item.get("created")  # 실제 필드명에 맞게 수정

                if title and url and date:
                    all_items.append({
                        "title": title,
                        "url": url,
                        "published_at": date.split("T")[0],  # YYYY-MM-DD 형식으로 변환
                    })

        except Exception as e:
            return []

        return self.filter_collected_items(all_items)