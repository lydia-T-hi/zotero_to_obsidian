import json
from pathlib import Path
from pyzotero import zotero


class ZoteroClient:
    def __init__(self, library_id: str, library_type: str, api_key: str):
        self.zot = zotero.Zotero(library_id, library_type, api_key)
        self._lib_id   = library_id
        self._lib_type = library_type
        self._api_key  = api_key

    # Zotero에서 논문으로 간주할 itemType 목록
    PAPER_TYPES = (
        "journalArticle || book || conferencePaper || thesis || preprint"
        " || report || document || magazineArticle || newspaperArticle"
        " || webpage || patent || presentation"
    )

    def get_papers(self, query: str = "", item_type: str = "All", limit: int = 100) -> list[dict]:
        type_map = {
            "Journal Article": "journalArticle",
            "Book": "book",
            "Conference Paper": "conferencePaper",
            "Thesis": "thesis",
            "Preprint": "preprint",
            "PDF": "attachment",
        }

        # 키워드가 있으면 더 많은 후보를 가져와서 클라이언트에서 부분 문자열 필터 적용
        fetch_limit = min(limit * 5, 500) if query else limit

        # ── 일반 논문 타입 가져오기 ────────────────────────────────────────────
        raw_items: list = []
        if item_type == "PDF":
            pass  # 아래 PDF 전용 로직만 실행
        else:
            params: dict = {"limit": fetch_limit}
            if item_type != "All" and item_type in type_map:
                params["itemType"] = type_map[item_type]
            else:
                params["itemType"] = self.PAPER_TYPES
            raw_items = self.zot.items(**params)

        # ── 독립 PDF 첨부파일 가져오기 (All 또는 PDF 필터일 때) ───────────────
        pdf_items: list = []
        if item_type in ("All", "PDF"):
            try:
                candidates = self.zot.items(itemType="attachment", limit=fetch_limit)
                for item in candidates:
                    data = item.get("data", {})
                    # 부모가 없는 최상위 PDF만 포함 (자식 첨부파일 제외)
                    if data.get("parentItem"):
                        continue
                    ct = data.get("contentType", "")
                    fn = data.get("filename", "").lower()
                    if ct == "application/pdf" or fn.endswith(".pdf"):
                        pdf_items.append(item)
            except Exception:
                pass

        papers: list[dict] = []

        for item in list(raw_items) + pdf_items:
            data = item.get("data", {})
            itype = data.get("itemType", "")

            if itype in ("note", "annotation"):
                continue

            if itype == "attachment":
                title = data.get("title") or data.get("filename") or "Untitled PDF"
                papers.append({
                    "key":         data.get("key", ""),
                    "title":       title,
                    "authors":     "Unknown",
                    "year":        "N/A",
                    "publication": "",
                    "abstract":    "",
                    "doi":         "",
                    "url":         data.get("url", ""),
                    "tags":        [t["tag"] for t in data.get("tags", [])],
                    "item_type":   "PDF",
                    "collections": data.get("collections", []),
                })
            else:
                creators = data.get("creators", [])
                authors = ", ".join(
                    c.get("lastName", c.get("name", ""))
                    for c in creators
                    if c.get("creatorType") == "author"
                ) or "Unknown"

                papers.append({
                    "key":         data.get("key", ""),
                    "title":       data.get("title", "Untitled"),
                    "authors":     authors,
                    "year":        data.get("date", "")[:4] if data.get("date") else "N/A",
                    "publication": (data.get("publicationTitle") or data.get("bookTitle")
                                    or data.get("conferenceName") or ""),
                    "abstract":    data.get("abstractNote", ""),
                    "doi":         data.get("DOI", ""),
                    "url":         data.get("url", ""),
                    "tags":        [t["tag"] for t in data.get("tags", [])],
                    "item_type":   data.get("itemType", ""),
                    "collections": data.get("collections", []),
                })

        if query:
            q = query.lower()
            papers = [
                p for p in papers
                if q in p["title"].lower()
                or q in p["authors"].lower()
                or q in p["abstract"].lower()
                or q in p["publication"].lower()
                or any(q in tag.lower() for tag in p["tags"])
            ]

        return papers[:limit]

    def get_annotations(self, item_key: str) -> list[dict]:
        """
        논문의 annotation/memo를 모두 가져옵니다.

        Zotero 구조:
          논문 (journalArticle)
          ├── 노트 (note)               ← 논문 직접 자식
          └── PDF 첨부 (attachment)
                ├── highlight/note/image annotation  ← PDF 자식
                └── ...
        """
        annotations = []

        # 1단계: 논문 직접 자식 (note + attachment 목록)
        paper_children = self.zot.everything(self.zot.children(item_key))

        attachment_keys = []
        for child in paper_children:
            data  = child.get("data", {})
            itype = data.get("itemType", "")

            if itype == "note":
                text = _strip_html(data.get("note", ""))
                if text.strip():
                    annotations.append(_make_note(data.get("key", ""), text))

            elif itype == "annotation":
                ann = _parse_annotation(data)
                if ann:
                    annotations.append(ann)

            elif itype == "attachment":
                attachment_keys.append(data.get("key", ""))

        # 2단계: PDF 첨부파일의 자식 (실제 annotation 저장 위치)
        for att_key in attachment_keys:
            if not att_key:
                continue
            try:
                att_children = self.zot.everything(self.zot.children(att_key))
            except Exception:
                continue

            for child in att_children:
                data  = child.get("data", {})
                itype = data.get("itemType", "")

                if itype == "annotation":
                    ann = _parse_annotation(data)
                    if ann:
                        annotations.append(ann)
                elif itype == "note":
                    text = _strip_html(data.get("note", ""))
                    if text.strip():
                        annotations.append(_make_note(data.get("key", ""), text))

        return annotations

    def get_annotation_image(self, annotation: dict) -> bytes | None:
        """
        image 타입 annotation을 PDF에서 직접 렌더링해 PNG bytes로 반환합니다.

        Zotero Web API는 이미지를 직접 제공하지 않으므로,
        annotationPosition(pageIndex + rects)으로 PDF 영역을 크롭합니다.
        - linked_file: 로컬 경로에서 직접 읽기
        - imported_file: zot.file()로 다운로드
        """
        import fitz  # PyMuPDF

        parent_item  = annotation.get("parent_item", "")
        position_str = annotation.get("position", "")

        if not parent_item or not position_str:
            return None

        try:
            pos      = json.loads(position_str) if isinstance(position_str, str) else position_str
            page_idx = int(pos.get("pageIndex", 0))
            rects    = pos.get("rects", [])
            if not rects:
                return None
            x1, y1, x2, y2 = rects[0]
        except Exception:
            return None

        pdf_bytes = self._get_pdf_bytes(parent_item)
        if not pdf_bytes:
            return None

        try:
            doc  = fitz.open(stream=pdf_bytes, filetype="pdf")
            page = doc[page_idx]
            # PDF 좌표계: 좌하단 원점(y↑) → fitz: 좌상단 원점(y↓)
            ph   = page.rect.height
            clip = fitz.Rect(x1, ph - y2, x2, ph - y1)
            mat  = fitz.Matrix(2.0, 2.0)   # 2× 고해상도
            pix  = page.get_pixmap(matrix=mat, clip=clip)
            doc.close()
            return pix.tobytes("png")
        except Exception:
            return None

    def _get_pdf_bytes(self, attachment_key: str) -> bytes | None:
        """PDF attachment bytes를 반환합니다 (로컬/클라우드 모두 처리)."""
        try:
            att       = self.zot.item(attachment_key)
            data      = att.get("data", {})
            link_mode = data.get("linkMode", "")

            if link_mode == "linked_file":
                local_path = data.get("path", "")
                if local_path:
                    return Path(local_path).read_bytes()
            else:
                return self.zot.file(attachment_key)
        except Exception:
            pass
        return None

    def get_collections(self) -> list[dict]:
        cols = self.zot.collections()
        return [{"key": c["data"]["key"], "name": c["data"]["name"]} for c in cols]


# ── helpers ───────────────────────────────────────────────────────────────────

def _parse_annotation(data: dict) -> dict | None:
    ann_type = data.get("annotationType", "")
    text     = (data.get("annotationText")    or "").strip()
    comment  = (data.get("annotationComment") or "").strip()
    key      = data.get("key", "")

    base = {
        "key":         key,
        "type":        ann_type,
        "text":        text,
        "comment":     comment,
        "color":       (data.get("annotationColor") or "").lower(),
        "page":        data.get("annotationPageLabel") or "",
        "tags":        [t["tag"] for t in data.get("tags", [])],
        "image":       None,
        "parent_item": data.get("parentItem") or "",
        "position":    data.get("annotationPosition") or "",
    }

    if ann_type == "image":
        return base

    if not text and not comment:
        return None

    return base


def _make_note(key: str, text: str) -> dict:
    return {
        "key":     key,
        "type":    "note",
        "text":    text,
        "comment": "",
        "color":   "",
        "page":    "",
        "tags":    [],
        "image":   None,
    }


def _strip_html(html: str) -> str:
    import re
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"&nbsp;", " ", text)
    text = re.sub(r"&amp;",  "&", text)
    text = re.sub(r"&lt;",   "<", text)
    text = re.sub(r"&gt;",   ">", text)
    text = re.sub(r"\s+",    " ", text)
    return text.strip()
