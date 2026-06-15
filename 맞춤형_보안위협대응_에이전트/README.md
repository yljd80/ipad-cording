## 📁 Folder Structure (폴더 구조)

```text
├── config/                                 # 프로젝트 전체 환경설정 및 정책 관리
│   ├── __init__.py
│   └── settings.py                         # API Key, DB 연결 설정 (OpenAI, 환경변수 로드)
│
├── src/                                    # 애플리케이션 핵심 소스코드 디렉토리
│   ├── __init__.py
│   ├── main.py                             # FastAPI 진입점 (REST API 엔드포인트 정의)
│   ├── scheduler_manager.py                # 동적 스케줄 관리 (APScheduler 기반)
│   │
│   ├── agents/                             # LLM 기반 지능형 Agent 모듈
│   │   ├── __init__.py
│   │   ├── base_agent.py                   # OpenAI gpt-4o-mini 기반 에이전트 기본 클래스
│   │   ├── collector_generator_agent.py    # 피드 정보 분석 후 Collector 동적 생성 Agent ⭐
│   │   ├── collection_agent.py             # 위협 정보 수집 실행 Agent
│   │   ├── base_agent.py                   # 공통 에이전트 클래스 (LLM 인스턴스 초기화, 토큰/비용 로깅)
│   │   ├── matcher.py                      # [1차/2차] 문맥 분석 기반 모호한 버전 범위 판별 및 SBOM 매칭 에이전트
│   │   ├── evaluator.py                    # [3차] 기업 맞춤형 복합 위험도 추론 에이전트
│   │   └── generator.py                    # [4차] 조치 가이드 및 탐지 패턴(YARA/Snort) 생성 에이전트
│   │
│   ├── collectors/                         # 외부 위협 데이터 수집기
│   │   ├── __init__.py                     # Collector Registry 관리 (동적 생성/등록/제거)
│   │   ├── base_collector.py               # 모든 수집기의 추상 기본 클래스
│   │   ├── preset_collectors.py            # 기본 수집처 (FCTI, 보안뉴스, KRCERT)
│   │   ├── generated/                      # 동적 생성 Collector (LLM 자동 생성)
│   │   ├── README.md                       # Collector 워크플로우 상세 문서
│   │   └── fcti/                           # FCTI API 관련 파일
│   │
│   ├── preprocessor/                       # 데이터 전처리 및 추출 모듈 ⭐
│   │   ├── __init__.py
│   │   ├── text_preprocessor.py            # [1단계] 텍스트 정제 & Chunking
│   │   ├── schema_extractor.py             # [2단계] 추출 스키마 정의 & 자산 매칭
│   │   ├── data_extractor.py               # [3단계] LLM 추출 (Few-shot, CoT)
│   │   ├── validator.py                    # [4단계] 데이터 검증 & 품질 평가
│   │   └── feedback_handler.py             # [5단계] 피드백 루프 & 재시도 로직
│   │
│   └── utils/                              # 시스템 공통 유틸리티 모듈
│       ├── __init__.py
│       ├── database.py                     # SQLAlchemy 모델 및 DB 연결
│       ├── security.py                     # API Key 암호화/복호화/마스킹 처리
│       └── logger.py                       # 시스템 로그 (민감정보 보호)
│
├── frontend/                               # Streamlit 웹 프론트엔드
│   ├── app.py                              # Streamlit 메인 진입점
│   └── pages/                              # 페이지별 기능 모듈
│       └── feed_management.py              # 피드 설정 관리 페이지
│
├── tests/                                  # 시스템 검증을 위한 테스트 스위트
│   ├── __init__.py
│   ├── test_collector_generator.py         # Collector 동적 생성 테스트
│   ├── test_scheduler.py                   # 동적 스케줄 관리 테스트
│   └── test_security.py                    # 보안 기능 검증 테스트
│
├── data/                                   # 샘플 데이터 및 자산 정보
│   ├── easm_external_assets.json           # 외부 노출 자산 샘플 (100개)
│   ├── easm_external_assets.csv
│   ├── sbom_internal_servers.json          # 내부 서버 SBOM 샘플
│   └── sbom_internal_servers.csv
│
├── .env.example                            # 환경변수 설정 가이드 (API Key 등)
├── .gitignore                              # Git 형상관리 제외 대상
├── CLAUDE.md                               # 개발 가이드 (필수 준칙)
├── README.md                               # 본 문서 (프로젝트 개요 및 폴더 구조)
└── requirements.txt                        # 프로젝트 의존성 패키지 명세서
```



## AI Agent Workflow
![워크플로우 이미지](./Threat%20Intelligence-2026-06-06-104757.png)

## Test Taxonomy

수집 정확도 

## 실행 방법

1️⃣ 앱 실행하기

# 먼저 FastAPI 서버 시작 (다른 터미널)
uvicorn src.main:app --reload --host 127.0.0.1 --port 8000

# 별도 터미널에서 Streamlit 앱 실행
streamlit run frontend/app.py
자동으로 브라우저에서 http://localhost:8501 로 열려요.