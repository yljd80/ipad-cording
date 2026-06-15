# framework_builder — 보안 수준 진단 파이프라인

규정을 **AI가 읽어 진단 체크리스트를 만들고(빌드)**, 회사 증빙을 **AI가 읽어 현황을 채워
1~5점으로 진단한다(진단)**. 1단계(프레임워크 생성)부터 4단계(채점)까지의 도구 일체.

> 운영 모델: **A 빌드**(규정→체크리스트+현황양식, 규정 갱신 시) / **B 진단**(회사 증빙→현황 채움→채점, 회사마다).
> 자세한 흐름은 [`docs/1_파이프라인_로직.md`](docs/1_파이프라인_로직.md), 실행은 [`docs/2_실행_가이드.md`](docs/2_실행_가이드.md).

## 설계 원칙 — 데이터와 표현 분리 (2트랙)

```
규정 ──(AI 추출·병합·루브릭)──▶ data/controls.yaml ──(결정적 생성기)──▶ build/*.xlsx ──▶ 산출물/
      ↑ AI 담당(프롬프트+검증)        단일 출처(YAML)        ↑ 코드 담당(수식·서식)   확정 발행
```

- 통제·근거·루브릭은 `data/controls.yaml`에서만 관리한다(엑셀에 로직을 섞지 않음).
- **규정 비종속**: 특정 규정에 한정하지 않는다. `src/sources.py`의 `SOURCES`에 한 줄 추가하면
  새 규정이 같은 방식으로 추출·병합된다(이름은 라벨일 뿐).
- 환각 방지: AI는 근거를 `{ref, quote}`로만 반환 → 코드가 원문 실재를 대조(`verify.py`), 출처는 코드가 스탬프.

## 폴더 구조

```
framework_builder/
├─ data/                 파이프라인 데이터(YAML)
│  ├─ controls.yaml      통제 데이터 단일 출처 (현재 202개)
│  ├─ areas.yaml         12영역 분류표(코드 AC/NW/…)
│  ├─ master_items.yaml  공통 현황 항목(규정 중립)
│  └─ backup/            병합·루브릭 실행 전 자동 백업 (git 제외, 재생성)
├─ prompts/              규정 비종속 AI 프롬프트(추출·병합·후보제안·검토·루브릭)
├─ src/                  로직 모듈(아래)
├─ scripts/              실행 엔트리포인트(아래)
├─ docs/                 설명·운영·개발 문서 (README 제외)
├─ build/                개발용 출력(.xlsx·로그) — 확정 시 ../산출물/ 로 발행 (git 제외, 재생성)
├─ .env(.example)        API 키·모델·서버(base_url) 설정
└─ requirements.txt
```

## 코드 안내 — 폴더·파일별 역할 (처음 보는 분용)

> 큰 그림: **`scripts/`(실행 버튼) → `src/`(로직) → `prompts/`(AI 지시문) + `data/`(데이터)** 로 동작.
> `scripts/`의 파일을 실행하면 그 안에서 `src/`의 모듈을 불러 쓰고, `src/`의 AI 모듈은 `prompts/`의
> 지시문으로 호출하며, 결과는 `data/`(중간) → `build/`(개발 출력) → `산출물/`(확정)로 흐른다.

### `data/` — 데이터 (단일 출처)
| 파일 | 내용 |
|------|------|
| `controls.yaml` | **통제 단일 출처(202개)**. 통제별 점검질문·근거(규정 조항)·루브릭(1~5)·위험도 |
| `master_items.yaml` | **공통 현황 항목(124개)**. 규정 중립 현황 질문·수집방식(담당자입력/증빙확인)·통제 매핑 |
| `areas.yaml` | 12개 보안영역 분류표(코드 AC/NW/DR…) |
| `backup/` | 병합·루브릭 실행 전 controls 자동 백업(git 제외, 재생성) |

### `prompts/` — AI 지시문 (규정 비종속)
| 파일 | 쓰는 모듈 | 무엇을 시키나 |
|------|-----------|----------------|
| `extract_controls.md` | extract | 규정 조항 → 점검사항 도출 |
| `merge_controls.md` | merge | 같은 의무 그룹핑 |
| `propose_merges.md` | propose | 통합 후보 제안 |
| `review_merges.md` | review | 후보 적대적 검토 |
| `build_rubric.md` | rubric | 1~5 루브릭 재설계 |
| `extract_master_items.md` | master_items | 통제 → 공통 현황 항목 |
| `fill_fact.md` | fill | 증빙 읽어 현황 채움(환각방지) |
| `score_control.md` | score | 현황+루브릭 → 점수 |

### `src/` — 로직 모듈 (import해서 쓰는 부분)
| 파일 | 역할 | 구간 |
|------|------|------|
| `config` | 설정 로딩 + **AI 호출(`complete_json`)** + OpenAI↔Gemini 전환 | 공통 |
| `styles` | 엑셀 공통 서식 | 공통 |
| `sources` | 적용 규정 목록 + 원문 청크 로딩 | 1빌드 |
| `ingest` | 규정 PDF/XLSX → 조항/인증기준 청킹 | 1빌드 |
| `extract` | AI 점검사항 추출 | 1빌드 |
| `verify` | 근거 인용이 원문에 실재하는지 대조(환각 제거) | 1빌드 |
| `merge` | 같은 의무 병합(근거 합치기·위험도 최댓값) | 1빌드 |
| `propose` | 병합 후보 제안(AI) | 1빌드 |
| `review` | 후보 적대적 독립검토·분류(AI) | 1빌드 |
| `rubric` | 1~5 루브릭 재설계(근거 원문 기반, AI) | 1빌드 |
| `checklist` | controls.yaml → 진단 체크리스트 엑셀 | 1빌드 |
| `scoring` | 가중평균·등급 점수엔진(엑셀 수식) | 1빌드 |
| `publish` | 표지(준거기준 메타) 부착·산출물 발행 | 1빌드 |
| `master_items` | 통제 → 규정 중립 공통 현황 항목(AI) | 3현황 |
| `docloader` | 증빙 다형식 로더(PDF·WORD·XLSX·CSV·HWPX) | 3현황 |
| `fill` | 증빙 읽어 현황 자동채움(AI·환각방지) | 3현황 |
| `score` | 현황+루브릭 → 1~5점·미평가(AI) | 4진단 |

### `scripts/` — 실행 엔트리포인트 (직접 돌리는 것)
| 스크립트 | 역할 | 구간 |
|----------|------|------|
| **`build_all`** | A 빌드 드라이버: 아래 빌드 단계 순차 실행 | A |
| `run_pipeline` | 추출→병합→루브릭→체크리스트→발행 | A |
| `propose_merges` | 병합 후보 제안 → 검토표 xlsx | A |
| `review_merges` | 후보 적대적 검토 → 자동안전/사람필수 분류 | A |
| `apply_merges` | 승인된 병합 적용 → controls.yaml 갱신 | A |
| `build_rubrics` | 루브릭만 재설계(백업·전후비교) | A |
| `build_master_items` | 공통 현황 항목 추출 → master_items.yaml | A(3) |
| `build_master_form` | 현황 마스터 양식 발행 | A(3) |
| `publish_checklist` | 체크리스트 발행만 단독 | A |
| **`run_diagnosis`** | B 진단 드라이버: 채움+채점 순차 실행 | B |
| `fill_master` | 증빙 자동채움 → 현황 결과 | B(3) |
| `run_scoring` | 채점 + 점수엔진 집계 → 진단결과 발행 | B(4) |
| `list_models` | 사용 가능 모델 목록 | 점검 |
| `test_connection` | .env 키·모델·서버로 연결 테스트 | 점검 |

### `docs/` — 문서
실행 가이드·로직 설명·개발 일지. 처음이면 [`docs/1_파이프라인_로직.md`](docs/1_파이프라인_로직.md)부터.

### `build/` — 개발용 출력 (git 제외, 재생성)
중간 산출물·로그. 확정본은 코드가 상위 `산출물/`(체크리스트·현황양식)과 `4_보안진단/산출물/`(진단결과)로 발행.

## 파이프라인 (스크립트)

> 의존성: `pip3 install -r requirements.txt`. 경우별 상세는 [`docs/2_실행_가이드.md`](docs/2_실행_가이드.md).

### A. 빌드 — 규정 → 체크리스트 + 현황 양식 (규정 갱신 시)
```bash
python3 scripts/build_all.py            # run_pipeline → build_master_items → build_master_form (+버전보관)
python3 scripts/build_all.py --skip-extract   # 추출 생략, 현황항목·양식만 재생성
python3 scripts/build_all.py --dry-run        # 실행 계획만(호출 없음)
```

### B. 진단 — 회사 증빙 → 현황 채움 → 채점 (회사마다)
```bash
# 회사 정책 파일을 ../../3_보안정책_현행화/회사보안정책_원본/ 에 넣고
python3 scripts/run_diagnosis.py "<회사 정책 폴더>"   # fill_master → run_scoring → 4_보안진단/산출물
```
증빙확인 항목은 AI가 증빙 읽어 채우고(근거+인용), 증빙에 없으면 **근거불충분→담당자**(추측 금지).

### 개별(수동) 실행 — 드라이버 없이 단계별
```bash
# 빌드측: run_pipeline.py / build_master_items.py / build_master_form.py / build_rubrics.py / publish_checklist.py
# 병합 축소(제안→검토→승인): propose_merges.py → review_merges.py → apply_merges.py --auto-safe
# 진단측: fill_master.py <증빙> / run_scoring.py
# 점검: list_models.py(모델 목록) · test_connection.py(연결)
```

## 설정 (`.env`)

```
OPENAI_BASE_URL=        # 비우면 OpenAI 기본 서버. Gemini는 호환 엔드포인트 입력(.env.example 참고)
OPENAI_API_KEY=         # 키
OPENAI_MODEL=           # 추출·제안 모델 (list_models.py로 확인 후 입력)
OPENAI_REVIEW_MODEL=    # 병합 후보 적대적 검토(제안자와 다른 계열 → 독립성↑)
```
키는 `.env`에만 두고 커밋하지 않는다(.gitignore). 모델은 `list_models.py`로 확인 후 선택.
코드는 OpenAI 호환 `chat.completions` 표준을 쓰므로, `OPENAI_BASE_URL` 한 줄로
OpenAI ↔ Gemini 를 전환할 수 있다(코드 수정 불필요).

## 현재 상태

| 항목 | 상태 |
|------|------|
| 1단계 통제 데이터 | **202개** · 12영역 · 근거검증 100% · 루브릭 재설계 적용 |
| 3단계 현황 항목 | **124개**(규정 중립 공통항목) · 담당자입력 14 / 증빙확인 110 |
| 4단계 채점 | 현황+루브릭 → 1~5점·등급, 환각방지(근거 부족=미평가) |
| 통합 드라이버 | A 빌드(`build_all`) / B 진단(`run_diagnosis`) · `--dry-run` |
| 증빙 로더 | PDF·WORD(.docx)·엑셀(.xlsx)·CSV·HWPX (`.hwp`/`.doc`/`.xls`는 변환) |
| 제공사 전환 | OpenAI ↔ Gemini (`.env` `OPENAI_BASE_URL` 한 줄) |
| 산출물 | 체크리스트·현황양식(`../산출물/`) · 진단결과(`../../4_보안진단/산출물/`) · 빌드 버전보관(`../산출물/버전/`) |

**미완/주의**: 실제 회사 정책 전량 진단은 직전 시도가 **API 할당량 초과**로 중단(코드·로더 정상). 긴 작업 증분저장·재시도 미구현. 2·5단계 보류.

> 개발 경위·결정 이력은 [`docs/3_개발노트.md`](docs/3_개발노트.md), 운영·로직 설명은 [`docs/`](docs/) 폴더 참고.

## 개발 로드맵 (큰 틀)

> 전체 5단계 중 **1·3·4단계** 구현(2·5단계 보류). 아래는 실제 진행 이력.

| 구간 | 내용 | 상태 |
|------|------|------|
| 1단계 빌드 | 추출→근거검증→병합(+축소 워크플로)→루브릭→체크리스트·점수엔진→발행 | ✅ |
| 3단계 현황 | 규정 중립 공통 현황항목 추출 → 현황 양식 발행 → 증빙 자동채움(다형식·환각방지) | ✅ |
| 4단계 진단 | 통제↔현황 매핑 → 채점(루브릭) → 점수엔진 집계·등급 → 발행 | ✅ |
| 운영 | 통합 드라이버 A/B · 빌드 산출물 날짜별 버전보관 · OpenAI↔Gemini 전환 | ✅ |
| 다음 | 실데이터 전량 진단 · 긴작업 증분저장/재시도 · 사람검토 웹 UI · 갭분석·대시보드 | ⬜ |

## 스택

Python 3 · OpenAI 호환 Chat Completions(구조화 출력, OpenAI·Gemini 겸용) · openpyxl · PyYAML · pdfplumber · python-docx · python-dotenv
