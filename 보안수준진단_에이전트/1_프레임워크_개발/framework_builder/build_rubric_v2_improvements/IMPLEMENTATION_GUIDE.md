# 📖 build_rubric_v3 적용 가이드

**목표:** build_rubric_v3.md(=build_rubric_v2.md 개선버전) 프롬프트를 사용해 202개 루브릭을 v3 기준으로 재설계

**현재 상태:**
- ✅ build_rubric_v2.md를 v3 기준으로 개선 완료
- ✅ 정량적 측정 기준 및 감시 증거 추가
- ⏳ 202개 루브릭 재생성 필요

---

## 🚀 3단계 실행 방법

### **Step 1: v2 프롬프트 준비 (읽기만)**

```bash
# 위치: framework_builder/
# v2 프롬프트를 원본 위치에 임시 복사

cp build_rubric_v2_improvements/prompts/build_rubric_v2.md \
   prompts/build_rubric.md

echo "✅ v2 프롬프트 준비 완료"
```

**이 단계에서 일어나는 일:**
- `prompts/build_rubric.md` 내용이 v2로 변경됨
- 원본 .py 코드는 그대로
- 프롬프트를 읽을 때 v2 내용을 사용

---

### **Step 2: 전체 202개 루브릭 재생성**

```bash
# 위치: framework_builder/
# 원본 스크립트 그대로 실행 (코드 변경 X)

python3 scripts/build_rubrics.py
```

**이 단계에서 일어나는 일:**
```
scripts/build_rubrics.py 실행
  ↓
src/rubric.py의 build_one() 호출
  ↓
prompts/build_rubric.md 읽음 (현재 v2)
  ↓
202개 통제 각각의 루브릭을 v2 기준으로 재설계 (AI)
  ↓
data/controls.yaml 갱신 (v2 루브릭 적용)
```

**예상 시간:** 15~30분 (API 호출 포함)

**경과 확인:**
```
루브릭 재설계 대상 202개 (모델 claude-3-5-sonnet-20241022)
[1/202] AC-01: 단말기 사용자 확인 기록 유지... ✓
[2/202] AC-02: 계정 등록·해지 및 권한 변경 절차... ✓
...
```

---

### **Step 3: v2 결과 저장 및 원본 복구**

```bash
# 위치: framework_builder/

# 1. 생성된 controls.yaml을 v2로 저장
cp data/controls.yaml \
   build_rubric_v2_improvements/data/controls_v2.yaml

echo "✅ v2 결과 저장 완료: controls_v2.yaml"

# 2. 원본 프롬프트 복구
git checkout prompts/build_rubric.md

echo "✅ 원본 프롬프트 복구 완료"

# 3. 현재 상태 확인
git status
```

**결과:**
```
build_rubric_v2_improvements/data/
├── controls_v1_original.yaml    (참조용: 원본)
└── controls_v2.yaml             (신규: v2 루브릭 적용)
```

---

## 📊 결과 검증

### **1. 파일 비교**

```bash
# 원본과 v2 비교
diff -u data/controls.yaml \
         build_rubric_v2_improvements/data/controls_v1_original.yaml \
         | head -50

# 또는 v2 파일 직접 확인
head -100 build_rubric_v2_improvements/data/controls_v2.yaml
```

### **2. 루브릭 길이 확인**

```bash
# AC-01의 루브릭 길이 비교
python3 << 'EOF'
import yaml

# v1 원본
with open('build_rubric_v2_improvements/data/controls_v1_original.yaml') as f:
    v1 = yaml.safe_load(f)

# v2 생성본
with open('data/controls.yaml') as f:
    v2 = yaml.safe_load(f)

# AC-01 비교
print("=== AC-01 루브릭 길이 ===")
for level in "12345":
    v1_text = v1[0]['rubric'].get(level, '')
    v2_text = v2[0]['rubric'].get(level, '')
    print(f"{level}점: v1={len(v1_text)}자 → v2={len(v2_text)}자")
    if v1_text != v2_text:
        print(f"  변경됨 ✓")
EOF
```

### **3. 전후 비교 Excel**

생성된 파일:
```
build/루브릭_전후비교_YYYY-MM-DD.xlsx
```

**자동 생성됨** (scripts/build_rubrics.py에서)

---

## 🔄 빠른 참조 (한 줄 요약)

```bash
# 1-2-3 한 번에 실행 (주의: 30분 소요)
cp build_rubric_v2_improvements/prompts/build_rubric_v2.md prompts/build_rubric.md && \
python3 scripts/build_rubrics.py && \
cp data/controls.yaml build_rubric_v2_improvements/data/controls_v2.yaml && \
git checkout prompts/build_rubric.md
```

---

## ⚙️ 원리: 왜 .py 코드를 안 고쳐도 되는가?

### **src/rubric.py의 핵심 로직**

```python
# 라인 13
PROMPT_PATH = config.ROOT / "prompts" / "build_rubric.md"

# 라인 61 - build_one() 함수
text = Path(PROMPT_PATH).read_text(encoding="utf-8")
system = text.split("# SYSTEM")[0].split("# SYSTEM", 1)[1].strip()
task = ("# TASK" + text.split("# TASK")[1])
```

**핵심:** PROMPT_PATH에서 **파일 내용을 읽음만** 함
→ 파일 내용(v2)만 바뀌면, AI가 v2 기준으로 처리 ✅

### **따라서**
- ✅ `prompts/build_rubric.md` 내용만 v2로 교체
- ✅ `src/rubric.py` 코드는 그대로 사용
- ✅ `scripts/build_rubrics.py` 코드는 그대로 사용
- ✅ 나머지 부분도 변경 없음

---

## 📝 상세 실행 절차 (초보용)

### **준비 (5분)**
1. 터미널을 `framework_builder/` 디렉토리로 엽니다
2. `.env` 파일에 API 키가 있는지 확인합니다

### **실행 (25분)**

**터미널 1번 명령:**
```bash
cp build_rubric_v2_improvements/prompts/build_rubric_v2.md prompts/build_rubric.md
```

**터미널 2번 명령:**
```bash
python3 scripts/build_rubrics.py
```

진행 상황을 지켜봅니다:
```
[1/202] AC-01: ... ✓
[2/202] AC-02: ... ✓
...
[202/202] ... ✓

저장: data/controls.yaml
루브릭 재설계 완료!
```

### **정리 (5분)**

**터미널 3번 명령:**
```bash
cp data/controls.yaml build_rubric_v2_improvements/data/controls_v2.yaml
```

**터미널 4번 명령:**
```bash
git checkout prompts/build_rubric.md
```

### **확인 (5분)**

```bash
# v2 파일이 제대로 생성되었나?
ls -lh build_rubric_v2_improvements/data/controls_v2.yaml

# 결과를 비교해보고 싶으면
ls -lh build/루브릭_전후비교_*.xlsx
```

---

## ⚠️ 주의사항

### **절대 하면 안 될 것**
- ❌ `src/rubric.py` 수정
- ❌ `scripts/build_rubrics.py` 수정
- ❌ `data/controls.yaml` 수정 (재생성되므로)

### **만약 실수했다면**
```bash
# 1. v2 프롬프트를 부실 수정한 경우
git checkout prompts/build_rubric.md
cp build_rubric_v2_improvements/prompts/build_rubric_v2.md prompts/build_rubric.md

# 2. 원본 .py를 부실 수정한 경우
git checkout src/rubric.py scripts/build_rubrics.py
```

---

## 🎯 최종 상태

**실행 완료 후:**
```
✅ data/controls.yaml              (원본 - v1 유지)
✅ build_rubric_v2_improvements/data/controls_v2.yaml  (새 파일 - v2)
✅ build/루브릭_전후비교_*.xlsx    (비교표 - 자동생성)
✅ prompts/build_rubric.md         (원본 복구 - v1)
✅ src/rubric.py                   (변경 없음 - 원본)
✅ scripts/build_rubrics.py        (변경 없음 - 원본)
```

---

## 📞 문제 해결

### **"ModuleNotFoundError: yaml"**
```bash
pip install pyyaml openpyxl python-dotenv
python3 scripts/build_rubrics.py
```

### **"API 키 오류"**
```bash
# .env 파일 확인
cat .env
# OPENAI_API_KEY가 설정되어 있나?
```

### **"권한 오류 (Permission denied)"**
```bash
# 스크립트에 실행 권한 부여
chmod +x scripts/build_rubrics.py
python3 scripts/build_rubrics.py
```

---

## 📊 예상 결과

### **실행 전**
```
AC-01 루브릭 (v1):
  1점 (32자): 접속 단말기의 정당한 사용자 여부를...
  2점 (39자): 일부 단말 접속 기록은 남기지만...
  ...
```

### **실행 후**
```
AC-01 루브릭 (v2):
  1점 (98자):  단말기 접속 기록과 사용자 확인 기준이...
  2점 (104자): 일부 단말(예: 코어뱅킹·결제시스템)에서만...
  ...
```

**변화:** 짧고 모호함 → 길고 구체적 ✅

---

## ✅ 완료 체크리스트

```
실행 전:
☐ API 키 확인 (.env)
☐ 라이브러리 설치 (yaml, openpyxl)

실행 중:
☐ Step 1: v2 프롬프트 복사
☐ Step 2: build_rubrics.py 실행 (25분)
☐ Step 3: 결과 저장 (controls_v2.yaml)
☐ Step 4: 원본 복구 (build_rubric.md)

검증:
☐ controls_v2.yaml 파일 확인
☐ 루브릭 길이 확인 (80~120자)
☐ 전후 비교 Excel 확인
☐ 샘플 항목 검증
```

---

## 🎓 참고

- **문제점:** [build_rubric_improvements.md](prompts/build_rubric_improvements.md)
- **테스트 결과:** [test_rubric_improvement.md](prompts/test_rubric_improvement.md)
- **수동 검증:** [test_v2_manual_validation.md](test_results/test_v2_manual_validation.md)
