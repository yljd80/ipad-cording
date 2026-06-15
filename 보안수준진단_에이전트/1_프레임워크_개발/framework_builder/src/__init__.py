"""보안 수준 진단 프레임워크 빌더 — 생성기 패키지.

모듈은 단계별로 추가된다:
  model      데이터 모델 + controls.yaml 로더          (P1)
  checklist  ① 진단 체크리스트 생성기                  (P2)
  scoring    점수엔진(가중치·합산·등급) 수식           (P3)
  status     ② 현황마스터 생성기                       (P4)
  gap        ③ 갭분석 생성기                           (P5)
  dashboard  대시보드 시트 생성기                       (P6)
  styles     공통 서식 헬퍼
"""

__version__ = "0.0.0"  # P0
