# 📚 Zotero → Obsidian AI 논문 분석기

Zotero에 저장된 논문을 불러와 AI로 분석·요약하고, Obsidian에 마크다운 노트로 저장하는 Streamlit 웹앱입니다.

---

## 주요 기능

- **논문 목록 조회** — Zotero 라이브러리에서 논문 검색 및 필터링 (제목·저자·초록·태그 부분 문자열 검색)
- **주석 불러오기** — Zotero PDF 하이라이트·메모·이미지 캡처 자동 수집
- **AI 요약 생성** — 4가지 분석 모드 지원
  - ⚡ **Quick** — 핵심 5줄 요약 (500자 이내)
  - 🔍 **Deep** — 섹션별 심층 분석 보고서
  - 🎓 **Teach** — 강의 슬라이드 개요 변환
  - 📖 **Thesis** — 선행연구 정리 및 연구 갭 도출
- **Obsidian 저장** — YAML frontmatter + 초록 + AI 요약 + 주석을 `.md` 파일로 저장
- **AI Q&A** — 개별 논문에 대해 채팅으로 질문

---

## 사전 준비 사항

### 0. Git 설치(이미 설치 되어 있으면 건너뛰기)
[Git](https://git-scm.com/)
(각자 OS에 맞춰 설치)

### 1. Python 3.10 이상

[python.org](https://www.python.org/downloads/) 에서 설치합니다.
설치 확인:
```bash
python --version
```

### 2. Zotero 계정 및 API 키

1. [zotero.org](https://www.zotero.org/) 에서 계정 생성
2. **Settings → Feeds/API → Create new private key** 에서 API 키 발급
3. 같은 페이지의 **"Your userID for use in API calls"** 숫자를 Library ID로 사용

### 3. OpenAI API 키

1. [platform.openai.com](https://platform.openai.com/api-keys) 에서 API 키 발급
2. `sk-proj-...` 형식의 키

### 4. Obsidian Vault

1. [obsidian.md](https://obsidian.md/) 에서 설치
2. 저장할 Vault 폴더 경로 확인 (예: `C:/Users/YourName/Documents/MyVault`)

---

## 설치 및 실행

### Windows

```bash
# 저장소 클론
git clone https://github.com/lydia-T-hi/zotero_to_obsidian.git
cd zotero_to_obsidian

# run.bat 실행 (가상환경 생성 + 패키지 설치 + 앱 시작 자동 처리)
run.bat
```
* Git이 설치 되어 있는데도, clone이 안되면 시스템> 환경변수에서 Path 설정 확인 후 안되어 있으면
* '환경 변수’로 들어가서 ‘시스템 변수’의 ‘Path’에 Git의 설치 경로(C:\Program Files\Git\bin과 C:\Program Files\Git\cmd)를 추가
* 추가해도 되지 않으면 리부팅
  
### macOS / Linux

```bash
git clone https://github.com/lydia-T-hi/zotero_to_obsidian.git
cd zotero_to_obsidian

python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```
* run.bat 실행하고 가상환경 설치 하느라 시간이 좀 걸립니다.
* 브라우저에서 `http://localhost:8501` 이 자동으로 열립니다.
* (열리지 않을떄, 터미널 창으로 가보면 Streamlit 사용을 위해 email 입력 대기 중일 수도 있음)

---

## 초기 설정

앱 실행 후 왼쪽 사이드바의 **⚙️ 설정 편집** 에서 다음 항목을 입력하고 **💾 저장** 을 누릅니다.

| 항목 | 설명 |
|------|------|
| Zotero API Key | Zotero에서 발급한 개인 API 키 |
| Zotero Library ID | Zotero 설정 페이지의 userID (숫자) |
| Library Type | 개인 라이브러리: `user` / 그룹: `group` |
| OpenAI API Key | `sk-proj-...` 형식의 OpenAI 키 |
| 모델 | 기본값 `gpt-4o` 권장 |
| Obsidian Vault 경로 | Obsidian Vault 폴더의 절대 경로 |
| 저장 폴더 | Vault 내 저장될 하위 폴더명 (기본값: `Papers`) |

설정은 프로젝트 루트의 `config.json` 에 저장되며, `.gitignore` 에 의해 Git 추적에서 제외됩니다.

---

## 사용 방법

### 1단계 — 논문 불러오기 (📄 논문 목록 탭)

1. 검색어 입력 (제목·저자·키워드·태그 포함 검색)
2. 유형 필터 선택 (All / Journal Article / Conference Paper / Book / Thesis / Preprint / PDF)
3. **🔄 불러오기** 클릭

### 2단계 — 요약 생성 및 저장 (✨ 요약 & 저장 탭)

1. 목록 탭에서 논문 체크박스 선택
2. **📎 주석 불러오기** — Zotero PDF의 하이라이트·메모·이미지 수집
3. 분석 모드 선택 (Quick / Deep / Teach / Thesis)
4. **🤖 AI 요약 생성** — OpenAI API 호출 (논문 수에 따라 수십 초 소요)
5. **💾 전체 Obsidian 저장** — 선택한 논문 일괄 저장

각 논문 패널에서 **💾 이 논문만 저장** 으로 개별 저장도 가능합니다.

### 3단계 — AI에게 질문 (💬 AI에게 질문 탭)

논문을 선택한 뒤 질문을 입력하면 초록·주석·AI 요약을 바탕으로 답변합니다.

---

## 출력 파일 형식

Obsidian에 저장되는 `.md` 파일 예시:

```markdown
---
title: "논문 제목"
authors:
  - "저자명"
year: 2024
publication: "학술지명"
doi: "10.xxxx/..."
tags:
  - paper
  - zotero
date_added: 2024-01-01
---

# 논문 제목

## 📄 초록
...

---

# 논문 분석 보고서
...

---

## 📎 원본 주석 (Zotero Annotations)
...
```

---

## 의존 패키지

| 패키지 | 용도 |
|--------|------|
| `streamlit` | 웹 UI |
| `pyzotero` | Zotero API 연동 |
| `openai` | GPT 요약·질의응답 |
| `pymupdf` | PDF에서 이미지 annotation 렌더링 |
| `requests` | HTTP 통신 |

---

## 주의사항

- `config.json` 에는 API 키가 저장됩니다. **절대 Git에 커밋하지 마세요.** (`.gitignore` 에 포함되어 있습니다)
- PDF 이미지 annotation 렌더링은 Zotero 로컬 앱이 설치되어 있거나 파일이 Zotero 클라우드에 동기화된 경우에만 동작합니다.
- OpenAI API 사용 비용이 발생합니다. 논문 1편 기준 Deep 모드 약 $0.01~0.03 (gpt-4o 기준).
