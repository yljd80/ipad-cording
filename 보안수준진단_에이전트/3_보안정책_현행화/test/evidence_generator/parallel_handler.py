#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""병렬 처리 핸들러"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Callable, Dict, Any
import sys
import logging

logger = logging.getLogger(__name__)


class ParallelHandler:
    """병렬 처리를 담당하는 클래스"""

    def __init__(self, max_workers: int = 10):
        """
        Args:
            max_workers: 동시 처리 수 (기본 10)
        """
        self.max_workers = max_workers
        self.total = 0
        self.completed = 0
        self.failed = 0

    def process_items(
        self,
        items: List[str],
        process_func: Callable,
        on_progress: Callable = None
    ) -> Dict[str, Any]:
        """
        항목들을 병렬로 처리

        Args:
            items: 처리할 항목 리스트
            process_func: 각 항목을 처리할 함수 (item -> result)
            on_progress: 진행 상황 콜백 함수 (current, total, item_name)

        Returns:
            {'results': [...], 'completed': int, 'failed': int}
        """
        self.total = len(items)
        self.completed = 0
        self.failed = 0
        results = []

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # 모든 작업 제출
            future_to_item = {
                executor.submit(process_func, item): item
                for item in items
            }

            # 완료된 작업부터 처리
            for future in as_completed(future_to_item):
                item = future_to_item[future]

                try:
                    result = future.result()
                    self.completed += 1
                    results.append(result)

                except Exception as e:
                    self.failed += 1
                    logger.error(f"[{item}] 처리 실패: {str(e)}")
                    results.append({
                        'item': item,
                        'status': 'failed',
                        'error': str(e)
                    })

                # 진행 상황 콜백
                if on_progress:
                    on_progress(
                        current=self.completed + self.failed,
                        total=self.total,
                        item_name=item
                    )

        return {
            'results': results,
            'completed': self.completed,
            'failed': self.failed
        }
