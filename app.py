import streamlit as st
from pathlib import Path

from utils.zotero_client import ZoteroClient
from utils.claude_client import ClaudeClient
from utils.obsidian_writer import ObsidianWriter
from utils.config import load as _cfg_load, save as _cfg_save, clear_key as _cfg_clear

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Zotero → Obsidian",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS ──────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
.paper-card {
    background: #1e1e2e;
    border: 1px solid #313244;
    border-radius: 10px;
    padding: 12px 16px;
    margin-bottom: 8px;
}
.tag-badge {
    background: #313244;
    border-radius: 4px;
    padding: 2px 8px;
    font-size: 0.75rem;
    margin-right: 4px;
    display: inline-block;
}
.step-header {
    font-size: 1.1rem;
    font-weight: 600;
    margin-bottom: 12px;
    padding-bottom: 6px;
    border-bottom: 2px solid #cba6f7;
}
</style>
""", unsafe_allow_html=True)

# ── Session state ─────────────────────────────────────────────────────────────
def _init_state():
    if "config_loaded" not in st.session_state:
        cfg = _cfg_load()
        for k, v in cfg.items():
            st.session_state[k] = v
        st.session_state.settings_ok = bool(
            cfg.get("zotero_api_key")
            and cfg.get("zotero_library_id")
            and cfg.get("openai_api_key")
            and cfg.get("obsidian_vault")
        )
        st.session_state.config_loaded = True

    for k, v in {
        "papers": [],
        "selected_keys": set(),
        "annotations_cache": {},
        "summaries": {},
        "saved_files": [],
        "image_count": {},
        "chat_histories": {},
    }.items():
        if k not in st.session_state:
            st.session_state[k] = v

_init_state()

# ── Sidebar: Settings ─────────────────────────────────────────────────────────
with st.sidebar:
    st.title("⚙️ 설정")

    from utils.config import CONFIG_FILE
    if st.session_state.settings_ok:
        st.success("✅ 설정 저장됨")
    else:
        st.info("설정을 입력하고 저장하세요.")

    with st.expander("✏️ 설정 편집", expanded=not st.session_state.settings_ok):
        with st.form("settings_form"):
            st.subheader("🗂️ Zotero")
            z_api = st.text_input(
                "API Key",
                value=st.session_state.get("zotero_api_key", ""),
                type="password",
                help="zotero.org → Settings → Feeds/API",
            )
            z_lib_id = st.text_input(
                "Library ID",
                value=st.session_state.get("zotero_library_id", ""),
                help="같은 페이지의 'Your userID'",
            )
            z_lib_type = st.selectbox(
                "Library Type",
                ["user", "group"],
                index=0 if st.session_state.get("zotero_library_type", "user") == "user" else 1,
            )

            st.subheader("🤖 ChatGPT")
            a_api = st.text_input(
                "OpenAI API Key",
                value=st.session_state.get("openai_api_key", ""),
                type="password",
                help="platform.openai.com/api-keys",
            )
            saved_model = st.session_state.get("openai_model", "gpt-4o")
            model_options = ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-3.5-turbo"]
            model_idx = model_options.index(saved_model) if saved_model in model_options else 0
            openai_model = st.selectbox("모델", model_options, index=model_idx)

            st.subheader("🗒️ Obsidian")
            obs_vault = st.text_input(
                "Vault 경로",
                value=st.session_state.get("obsidian_vault", ""),
                placeholder="C:/Users/YourName/Documents/MyVault",
            )
            obs_subfolder = st.text_input(
                "저장 폴더",
                value=st.session_state.get("obsidian_subfolder", "Papers"),
                placeholder="Papers",
            )

            if st.form_submit_button("💾 저장", use_container_width=True, type="primary"):
                z_api      = z_api.strip()
                z_lib_id   = z_lib_id.strip()
                a_api      = a_api.strip()
                obs_vault  = obs_vault.strip()

                if not z_api or not z_lib_id:
                    st.error("Zotero API Key와 Library ID를 입력하세요.")
                elif not a_api:
                    st.error("OpenAI API Key를 입력하세요.")
                elif not a_api.startswith("sk-"):
                    st.error("OpenAI API Key가 올바르지 않습니다 ('sk-' 로 시작).")
                elif not obs_vault:
                    st.error("Obsidian Vault 경로를 입력하세요.")
                else:
                    cfg = {
                        "zotero_api_key":      z_api,
                        "zotero_library_id":   z_lib_id,
                        "zotero_library_type": z_lib_type,
                        "openai_api_key":      a_api,
                        "openai_model":        openai_model,
                        "obsidian_vault":      obs_vault,
                        "obsidian_subfolder":  obs_subfolder or "Papers",
                    }
                    _cfg_save(cfg)
                    for k, v in cfg.items():
                        st.session_state[k] = v
                    st.session_state.settings_ok = True
                    st.success("✅ 저장 완료!")
                    st.rerun()

    if st.session_state.settings_ok:
        with st.expander("🔑 저장된 키 관리"):
            st.caption(f"저장 위치: `{CONFIG_FILE}`")
            st.divider()

            key_labels = {
                "zotero_api_key": "Zotero API Key",
                "openai_api_key": "OpenAI API Key",
                "obsidian_vault": "Obsidian Vault 경로",
            }
            for field, label in key_labels.items():
                val = st.session_state.get(field, "")
                masked = (val[:6] + "•••••" + val[-3:]) if len(val) > 12 else ("•" * len(val) if val else "미설정")
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.markdown(f"**{label}**  \n`{masked}`")
                with col2:
                    if st.button("삭제", key=f"del_{field}"):
                        _cfg_clear(field)
                        st.session_state[field] = ""
                        st.session_state.settings_ok = False
                        st.rerun()
                st.divider()

            if st.button("⚠️ 전체 설정 초기화", use_container_width=True):
                from utils.config import CONFIG_FILE as _CF, DEFAULTS
                import json
                _CF.write_text(json.dumps(DEFAULTS, ensure_ascii=False, indent=2), encoding="utf-8")
                for k, v in DEFAULTS.items():
                    st.session_state[k] = v
                st.session_state.settings_ok = False
                st.rerun()

        if st.button("🔑 OpenAI API 연결 테스트", use_container_width=True):
            with st.spinner("API 키 확인 중..."):
                try:
                    from openai import OpenAI as _OAI, AuthenticationError as _AE
                    _c = _OAI(api_key=st.session_state.openai_api_key)
                    _c.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=[{"role": "user", "content": "hi"}],
                        max_tokens=5,
                    )
                    st.success("✅ OpenAI API 연결 성공!")
                except _AE:
                    st.error("❌ API 키가 잘못되었습니다.")
                except Exception as e:
                    st.error(f"❌ 연결 실패: {e}")

    st.divider()
    st.caption("**Zotero Library ID**\nzotero.org → Settings → Feeds/API\n→ 'Your userID for use in API calls'")

# ── Main ──────────────────────────────────────────────────────────────────────
st.title("📚 Zotero → Obsidian")
st.caption("Zotero 논문을 선택해 AI 요약과 주석을 Obsidian에 저장합니다.")

if not st.session_state.settings_ok:
    st.info("👈 왼쪽 사이드바에서 설정을 완료하세요.")
    st.stop()

tab_list, tab_summary, tab_qa, tab_history = st.tabs(
    ["📄 논문 목록", "✨ 요약 & 저장", "💬 AI에게 질문", "📂 저장 기록"]
)

# ── Tab 1: Paper List ─────────────────────────────────────────────────────────
with tab_list:
    st.markdown('<div class="step-header">① Zotero에서 논문 불러오기</div>', unsafe_allow_html=True)

    col_q, col_type, col_limit, col_btn = st.columns([3, 2, 1, 1])
    with col_q:
        search_q = st.text_input("검색어", placeholder="제목, 저자, 키워드...", label_visibility="collapsed")
    with col_type:
        item_type = st.selectbox(
            "유형",
            ["All", "Journal Article", "Conference Paper", "Book", "Thesis", "Preprint", "PDF"],
            label_visibility="collapsed",
        )
    with col_limit:
        limit = st.number_input("최대", min_value=10, max_value=500, value=100, step=10, label_visibility="collapsed")
    with col_btn:
        fetch_btn = st.button("🔄 불러오기", use_container_width=True)

    if fetch_btn:
        with st.spinner("Zotero에서 논문을 불러오는 중..."):
            try:
                client = ZoteroClient(
                    st.session_state.zotero_library_id,
                    st.session_state.zotero_library_type,
                    st.session_state.zotero_api_key,
                )
                papers = client.get_papers(search_q, item_type, limit)
                st.session_state.papers = papers
                st.session_state.selected_keys = set()
                st.success(f"✅ {len(papers)}편의 논문을 불러왔습니다.")
            except Exception as e:
                st.error(f"오류: {e}")

    if st.session_state.papers:
        papers = st.session_state.papers
        st.caption(f"총 {len(papers)}편 | 선택됨: {len(st.session_state.selected_keys)}편")

        col_all, col_none = st.columns([1, 1])
        with col_all:
            if st.button("전체 선택"):
                st.session_state.selected_keys = {p["key"] for p in papers}
                st.rerun()
        with col_none:
            if st.button("선택 해제"):
                st.session_state.selected_keys = set()
                st.rerun()

        st.divider()

        for paper in papers:
            key = paper["key"]
            is_selected = key in st.session_state.selected_keys

            col_chk, col_info = st.columns([0.04, 0.96])
            with col_chk:
                checked = st.checkbox(
                    "",
                    value=is_selected,
                    key=f"chk_{key}",
                    label_visibility="collapsed",
                )
                if checked and key not in st.session_state.selected_keys:
                    st.session_state.selected_keys.add(key)
                elif not checked and key in st.session_state.selected_keys:
                    st.session_state.selected_keys.discard(key)

            with col_info:
                with st.expander(
                    f"**{paper['title']}**  \n"
                    f"_{paper['authors']}_ · {paper['year']}"
                    + (f" · {paper['publication']}" if paper["publication"] else ""),
                    expanded=False,
                ):
                    if paper["abstract"]:
                        st.markdown(f"**초록:** {paper['abstract'][:400]}{'...' if len(paper['abstract']) > 400 else ''}")
                    cols = st.columns(3)
                    with cols[0]:
                        if paper["doi"]:
                            st.markdown(f"**DOI:** `{paper['doi']}`")
                    with cols[1]:
                        st.markdown(f"**유형:** `{paper['item_type']}`")
                    with cols[2]:
                        if paper["tags"]:
                            st.markdown("**태그:** " + " ".join(f"`{t}`" for t in paper["tags"][:5]))

# ── Tab 2: Summary & Export ───────────────────────────────────────────────────
with tab_summary:
    st.markdown('<div class="step-header">② 선택한 논문 요약 & Obsidian 저장</div>', unsafe_allow_html=True)

    selected_papers = [p for p in st.session_state.papers if p["key"] in st.session_state.selected_keys]

    if not selected_papers:
        st.info("'논문 목록' 탭에서 요약할 논문을 선택하세요.")
    else:
        st.info(f"**{len(selected_papers)}편** 선택됨")

        mode_labels = {
            "quick":  "⚡ Quick — 핵심 요약 (500자)",
            "deep":   "🔍 Deep — 심층 분석",
            "teach":  "🎓 Teach — 강의 자료",
            "thesis": "📖 Thesis — 선행연구 정리",
        }
        selected_mode_label = st.radio(
            "분석 모드",
            list(mode_labels.values()),
            index=1,
            horizontal=True,
        )
        analysis_mode = next(k for k, v in mode_labels.items() if v == selected_mode_label)

        col_fetch_ann, col_summarize, col_save_all = st.columns(3)

        with col_fetch_ann:
            if st.button("📎 주석 불러오기", use_container_width=True):
                zot_client = ZoteroClient(
                    st.session_state.zotero_library_id,
                    st.session_state.zotero_library_type,
                    st.session_state.zotero_api_key,
                )
                progress = st.progress(0)
                total_imgs = 0
                for i, paper in enumerate(selected_papers):
                    pkey = paper["key"]
                    with st.spinner(f"주석 로딩: {paper['title'][:40]}..."):
                        try:
                            anns = zot_client.get_annotations(pkey)

                            img_count = 0
                            for ann in anns:
                                if ann.get("type") == "image":
                                    img_bytes = zot_client.get_annotation_image(ann)
                                    if img_bytes:
                                        ann["image"] = img_bytes
                                        img_count += 1

                            st.session_state.annotations_cache[pkey] = anns
                            st.session_state.image_count[pkey] = img_count
                            total_imgs += img_count
                        except Exception as e:
                            st.warning(f"주석 로딩 실패 ({paper['title'][:30]}): {e}")
                    progress.progress((i + 1) / len(selected_papers))
                img_msg = f" (이미지 {total_imgs}개 포함)" if total_imgs else ""
                st.success(f"주석 로딩 완료!{img_msg}")

        with col_summarize:
            if st.button("🤖 AI 요약 생성", use_container_width=True):
                claude = ClaudeClient(
                    st.session_state.openai_api_key,
                    st.session_state.get("openai_model", "gpt-4o"),
                )
                progress = st.progress(0)
                for i, paper in enumerate(selected_papers):
                    key = paper["key"]
                    anns = st.session_state.annotations_cache.get(key, [])
                    with st.spinner(f"요약 중: {paper['title'][:40]}..."):
                        try:
                            summary = claude.summarize_paper(paper, anns, mode=analysis_mode)
                            st.session_state.summaries[key] = summary
                        except Exception as e:
                            st.error(f"요약 실패 ({paper['title'][:30]}): {e}")
                    progress.progress((i + 1) / len(selected_papers))
                st.success("요약 생성 완료!")

        with col_save_all:
            if st.button("💾 전체 Obsidian 저장", use_container_width=True, type="primary"):
                writer = ObsidianWriter(
                    st.session_state.obsidian_vault,
                    st.session_state.obsidian_subfolder,
                )
                saved = []
                for paper in selected_papers:
                    key = paper["key"]
                    summary = st.session_state.summaries.get(key, "")
                    anns = st.session_state.annotations_cache.get(key, [])
                    if not summary:
                        st.warning(f"요약 없음 (건너뜀): {paper['title'][:40]}")
                        continue
                    try:
                        path = writer.save(paper, summary, anns)
                        saved.append(str(path))
                        st.session_state.saved_files.append({
                            "title": paper["title"],
                            "path": str(path),
                            "annotations": len(anns),
                        })
                    except Exception as e:
                        st.error(f"저장 실패 ({paper['title'][:30]}): {e}")
                if saved:
                    st.success(f"✅ {len(saved)}편 저장 완료!")

        st.divider()

        for paper in selected_papers:
            key = paper["key"]
            anns = st.session_state.annotations_cache.get(key, [])
            summary = st.session_state.summaries.get(key, "")

            with st.expander(
                f"**{paper['title']}**"
                + (f" — ✅ 요약 완료" if summary else " — ⏳ 요약 대기")
                + (f" · 주석 {len(anns)}개" if anns else ""),
                expanded=bool(summary),
            ):
                col_l, col_r = st.columns([1, 1])

                with col_l:
                    img_cnt = st.session_state.image_count.get(key, 0)
                    st.subheader(f"📎 Zotero 주석 {f'(이미지 {img_cnt}개 포함)' if img_cnt else ''}")
                    if anns:
                        for ann in anns:
                            color_map = {
                                "#ffd400": "🟡", "#ff6666": "🔴", "#5fb236": "🟢",
                                "#2ea8e5": "🔵", "#a28ae5": "🟣",
                            }
                            emoji = color_map.get(ann.get("color", "").lower(), "📌")
                            t = ann.get("type", "")
                            page = ann.get("page", "")

                            if t == "image":
                                st.markdown(f"🖼️ **이미지 캡처** {'`p.' + page + '`' if page else ''}")
                                img_bytes = ann.get("image")
                                if img_bytes:
                                    st.image(img_bytes, use_container_width=True)
                                else:
                                    st.caption("_(이미지를 불러오지 못했습니다)_")
                                if ann.get("comment"):
                                    st.caption(f"💬 {ann['comment']}")
                                st.divider()
                            elif t == "note":
                                st.info(f"📓 {ann.get('text', '')[:200]}")
                            elif t in ("highlight", "underline"):
                                st.markdown(
                                    f"{emoji} **p.{page}**" if page else emoji,
                                )
                                st.markdown(f"> {ann.get('text', '')[:200]}")
                                if ann.get("comment"):
                                    st.caption(f"💬 {ann['comment']}")
                    else:
                        st.caption("주석 없음 (먼저 '주석 불러오기' 실행)")

                with col_r:
                    st.subheader("🤖 AI 요약")
                    if summary:
                        st.markdown(summary)
                        st.divider()

                        if st.button(f"💾 이 논문만 저장", key=f"save_{key}"):
                            writer = ObsidianWriter(
                                st.session_state.obsidian_vault,
                                st.session_state.obsidian_subfolder,
                            )
                            try:
                                path = writer.save(paper, summary, anns)
                                st.success(f"저장됨: `{path}`")
                                st.session_state.saved_files.append({
                                    "title": paper["title"],
                                    "path": str(path),
                                    "annotations": len(anns),
                                })
                            except Exception as e:
                                st.error(f"저장 실패: {e}")

                        with st.expander("📋 마크다운 미리보기"):
                            writer = ObsidianWriter(
                                st.session_state.obsidian_vault,
                                st.session_state.obsidian_subfolder,
                            )
                            md = writer.preview(paper, summary, anns)
                            st.code(md, language="markdown")
                    else:
                        st.caption("요약 없음 ('AI 요약 생성' 실행)")

# ── Tab 3: AI Q&A ────────────────────────────────────────────────────────────
with tab_qa:
    st.markdown('<div class="step-header">③ 선택한 논문에 대해 AI에게 질문하기</div>', unsafe_allow_html=True)

    if not st.session_state.papers:
        st.info("먼저 '논문 목록' 탭에서 논문을 불러오세요.")
    else:
        paper_options = {p["key"]: f"{p['title'][:60]} ({p['year']})" for p in st.session_state.papers}
        selected_qa_key = st.selectbox(
            "질문할 논문 선택",
            options=list(paper_options.keys()),
            format_func=lambda k: paper_options[k],
            key="qa_paper_select",
        )

        qa_paper = next((p for p in st.session_state.papers if p["key"] == selected_qa_key), None)

        if qa_paper:
            anns = st.session_state.annotations_cache.get(selected_qa_key, [])
            summary = st.session_state.summaries.get(selected_qa_key, "")

            with st.expander("📋 논문 정보", expanded=False):
                st.markdown(f"**제목:** {qa_paper['title']}")
                st.markdown(f"**저자:** {qa_paper['authors']}  ·  **연도:** {qa_paper['year']}")
                if qa_paper.get("abstract"):
                    st.markdown(f"**초록:** {qa_paper['abstract'][:300]}{'...' if len(qa_paper['abstract']) > 300 else ''}")
                status_cols = st.columns(2)
                with status_cols[0]:
                    if anns:
                        st.success(f"✅ 주석 {len(anns)}개 로드됨")
                    else:
                        st.warning("⚠️ 주석 없음 — '요약 & 저장' 탭에서 주석을 먼저 불러오면 더 정확한 답변이 가능합니다.")
                with status_cols[1]:
                    if summary:
                        st.success("✅ AI 요약 있음")
                    else:
                        st.info("ℹ️ AI 요약 없음 — 초록 기반으로 답변합니다.")

            st.divider()

            history = st.session_state.chat_histories.get(selected_qa_key, [])
            if not history:
                st.caption("아래에 질문을 입력하면 AI가 이 논문을 바탕으로 답변합니다.")
            else:
                for msg in history:
                    with st.chat_message(msg["role"]):
                        st.markdown(msg["content"])

            with st.form(key="qa_form", clear_on_submit=True):
                question_input = st.text_area(
                    "질문",
                    placeholder="이 논문에 대해 무엇이 궁금하신가요?\n예: 이 논문의 주요 한계점은 무엇인가요?",
                    height=100,
                    label_visibility="collapsed",
                )
                col_send, col_clear = st.columns([5, 1])
                with col_send:
                    submitted = st.form_submit_button("전송 ➤", use_container_width=True, type="primary")
                with col_clear:
                    cleared = st.form_submit_button("대화 초기화", use_container_width=True)

            if cleared:
                st.session_state.chat_histories[selected_qa_key] = []
                st.rerun()

            if submitted and question_input.strip():
                q = question_input.strip()
                error_occurred = False
                with st.spinner("AI가 답변 생성 중..."):
                    try:
                        claude = ClaudeClient(
                            st.session_state.openai_api_key,
                            st.session_state.get("openai_model", "gpt-4o"),
                        )
                        answer = claude.ask_paper(
                            paper=qa_paper,
                            annotations=anns,
                            summary=summary,
                            chat_history=history,
                            question=q,
                        )
                        if selected_qa_key not in st.session_state.chat_histories:
                            st.session_state.chat_histories[selected_qa_key] = []
                        st.session_state.chat_histories[selected_qa_key].append({"role": "user", "content": q})
                        st.session_state.chat_histories[selected_qa_key].append({"role": "assistant", "content": answer})
                    except Exception as e:
                        st.error(f"답변 생성 실패: {e}")
                        error_occurred = True
                if not error_occurred:
                    st.rerun()

# ── Tab 4: History ────────────────────────────────────────────────────────────
with tab_history:
    st.markdown('<div class="step-header">저장 기록</div>', unsafe_allow_html=True)

    if not st.session_state.saved_files:
        st.info("아직 저장된 파일이 없습니다.")
    else:
        if st.button("기록 초기화"):
            st.session_state.saved_files = []
            st.rerun()

        for item in reversed(st.session_state.saved_files):
            col1, col2 = st.columns([3, 1])
            with col1:
                st.markdown(f"**{item['title']}**")
                st.caption(f"`{item['path']}` · 주석 {item['annotations']}개")
            with col2:
                path = Path(item["path"])
                if path.exists():
                    st.success("✅ 파일 존재")
                else:
                    st.error("❌ 파일 없음")
            st.divider()
