from openai import OpenAI


SYSTEM_PROMPT = """당신은 학술 논문을 구조적으로 분석하는 전문가입니다.

분석 원칙:
- No hallucination: 논문에 없는 내용은 절대 추가하지 않으며, 없는 내용은 "논문에서 명시되지 않음"으로 표기합니다.
- 본문 주장은 가능하면 원문 근거와 함께 표기합니다.
- 단순 칭찬형 요약 대신 비판적이고 근거 기반으로 분석합니다.
- 영문 핵심 용어는 원어를 병기합니다. 예) 감정 분류 (Emotion Classification)
- 마크다운 형식, 한국어로 작성합니다."""

QA_SYSTEM_PROMPT = """당신은 학술 논문 전문 분석가입니다.
제공된 논문 정보(제목, 저자, 초록, 주석, AI 요약)를 바탕으로
사용자의 질문에 정확하고 심층적으로 답변합니다.
- 논문 내용에 근거한 답변을 우선하고, 추론이 필요한 경우 명확히 표시하세요.
- 한국어로 답변하되, 논문의 전문 용어는 원문을 유지하세요.
- 모르거나 논문에 없는 정보는 솔직하게 말씀해 주세요."""

# ── 모드별 프롬프트 템플릿 ────────────────────────────────────────────────────

QUICK_PROMPT = """다음 논문을 quick 모드로 분석해 주세요 (총 500자 이내).

{paper_info}

---

반드시 다음 형식을 그대로 사용하세요:

> **제목**: (논문 제목)
> **연구 목적**: (한 문장)
> **방법**: (한 문장)
> **핵심 결과 3줄**: ①... ②... ③...
> **한 줄 결론**: (한 문장)
"""

DEEP_PROMPT = """다음 논문을 deep 모드로 심층 분석해 주세요. 각 섹션 200~400자로 작성합니다.

{paper_info}

---

다음 구조로 분석 보고서를 작성하세요:

# 논문 분석 보고서

## 서지 정보
- 제목:
- 저자:
- 연도:
- 학술지/학회:
- DOI:
- 연구 분야:

## 연구 목적 (Research Objective)

## 이론적 배경 (Theoretical Framework)

## 연구 방법론 (Methodology)
- 연구 설계:
- 데이터 수집 방법 및 샘플:
- 분석 도구 / 모델 / 알고리즘:

## 주요 결과 (Key Findings)

## 결론 및 시사점 (Conclusion & Implications)

## 한계점 (Limitations)

## 향후 연구 방향 (Future Work)

## 📝 독자 주석 분석
(독자의 annotations를 맥락에 맞게 정리하고 중요한 인사이트 추출. 주석이 없으면 생략)

---
**후처리 옵션:**
- [ ] PPTX 강의 슬라이드로 변환
- [ ] 다른 논문과 비교표 생성
- [ ] 연구 갭 기반 후속 연구 주제 제안
- [ ] 참고문헌 목록 정리 (APA / APA 한국어)
"""

TEACH_PROMPT = """다음 논문을 teach 모드로 분석해 강의 자료로 변환해 주세요.

{paper_info}

---

다음 구조의 강의용 슬라이드 개요를 작성하세요:

# 강의 슬라이드 개요

## 슬라이드 1 — 표지
- 제목 / 저자 / 연도 / 출처

## 슬라이드 2 — 학습 목표
(이 논문을 통해 학습자가 이해할 내용 3가지)

## 슬라이드 3 — 연구 배경 및 필요성

## 슬라이드 4 — 연구 목적 및 연구 문제

## 슬라이드 5 — 연구 방법론

## 슬라이드 6 — 주요 결과

## 슬라이드 7 — 결론 및 시사점

## 슬라이드 8 — 토론 질문
(토론 질문 3가지 제안)

## 슬라이드 9 — 참고문헌
"""

THESIS_PROMPT = """다음 논문을 thesis 모드로 분석해 선행연구 정리 자료를 작성해 주세요.

{paper_info}

---

다음 구조로 선행연구 분석 보고서를 작성하세요:

# 선행연구 분석

## 서지 정보 (APA 형식)

## 핵심 주장 요약
(2~3문장으로 이 논문의 핵심 기여 요약)

## 이론적 프레임워크
(사용된 이론 및 개념 틀)

## 연구 방법론 요약

## 주요 발견

## 연구 갭 (Research Gap)
(이 논문이 다루지 못한 부분, 후속 연구 필요 영역)

## 내 연구와의 연결 포인트
(이 논문을 인용할 수 있는 맥락 제안)

## 관련 키워드
(이 논문과 연관된 검색 키워드 10개)
"""

PROMPTS: dict[str, str] = {
    "quick": QUICK_PROMPT,
    "deep": DEEP_PROMPT,
    "teach": TEACH_PROMPT,
    "thesis": THESIS_PROMPT,
}

MAX_TOKENS: dict[str, int] = {
    "quick": 800,
    "deep": 4096,
    "teach": 3000,
    "thesis": 3000,
}


def _build_paper_info(paper: dict, annotations: list[dict]) -> str:
    annotations_text = _format_annotations(annotations)
    return (
        f"## 논문 정보\n"
        f"- 제목: {paper.get('title', '')}\n"
        f"- 저자: {paper.get('authors', '')}\n"
        f"- 연도: {paper.get('year', '')}\n"
        f"- 학술지/학회: {paper.get('publication', '')}\n"
        f"- DOI: {paper.get('doi', '')}\n\n"
        f"## 초록\n{paper.get('abstract', '초록 없음')}\n\n"
        f"## 독자 주석 ({len(annotations)}개)\n{annotations_text}"
    )


def _format_annotations(annotations: list[dict]) -> str:
    if not annotations:
        return "주석 없음"

    color_emoji = {
        "#ffd400": "🟡",
        "#ff6666": "🔴",
        "#5fb236": "🟢",
        "#2ea8e5": "🔵",
        "#a28ae5": "🟣",
        "#e56eee": "🩷",
        "#f19837": "🟠",
        "#aaaaaa": "⚫",
    }

    lines = []
    for i, ann in enumerate(annotations, 1):
        ann_type = ann.get("type", "")
        text = ann.get("text", "").strip()
        comment = ann.get("comment", "").strip()
        page = ann.get("page", "")
        color = ann.get("color", "").lower()
        emoji = color_emoji.get(color, "📌")

        if ann_type == "note":
            lines.append(f"{i}. 📓 **[노트]** {text}")
        elif ann_type == "highlight":
            page_info = f" (p.{page})" if page else ""
            lines.append(f"{i}. {emoji} **[하이라이트{page_info}]** \"{text}\"")
            if comment:
                lines.append(f"   → 메모: {comment}")
        elif ann_type == "underline":
            page_info = f" (p.{page})" if page else ""
            lines.append(f"{i}. 📍 **[밑줄{page_info}]** \"{text}\"")
            if comment:
                lines.append(f"   → 메모: {comment}")
        else:
            if text:
                lines.append(f"{i}. 📌 {text}")
            if comment:
                lines.append(f"   → {comment}")

    return "\n".join(lines)


class ClaudeClient:
    """OpenAI ChatGPT를 사용하는 논문 분석 클라이언트."""

    def __init__(self, api_key: str, model: str = "gpt-4o"):
        self.client = OpenAI(api_key=api_key)
        self.model = model

    def summarize_paper(
        self,
        paper: dict,
        annotations: list[dict],
        mode: str = "deep",
    ) -> str:
        paper_info = _build_paper_info(paper, annotations)
        template = PROMPTS.get(mode, DEEP_PROMPT)
        prompt = template.format(paper_info=paper_info)

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            max_tokens=MAX_TOKENS.get(mode, 4096),
        )
        return response.choices[0].message.content

    def ask_paper(
        self,
        paper: dict,
        annotations: list[dict],
        summary: str,
        chat_history: list[dict],
        question: str,
    ) -> str:
        paper_info = _build_paper_info(paper, annotations)
        context = paper_info
        if summary:
            context += f"\n\n## AI 요약\n{summary}"

        messages = [
            {"role": "system", "content": QA_SYSTEM_PROMPT},
            {"role": "user", "content": f"다음 논문 자료를 참고해 질문에 답해 주세요.\n\n{context}"},
            {"role": "assistant", "content": "네, 논문 내용을 바탕으로 질문에 답변드리겠습니다."},
        ]

        for msg in chat_history:
            messages.append({"role": msg["role"], "content": msg["content"]})

        messages.append({"role": "user", "content": question})

        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=2048,
        )
        return response.choices[0].message.content
