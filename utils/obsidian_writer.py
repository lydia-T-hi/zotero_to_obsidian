import re
from datetime import datetime
from pathlib import Path


class ObsidianWriter:
    def __init__(self, vault_path: str, subfolder: str = "Papers"):
        self.vault_path  = Path(vault_path)
        self.papers_dir  = self.vault_path / subfolder
        # 이미지 저장 위치: vault/attachments/
        self.attach_dir  = self.vault_path / "attachments"

    def _sanitize_filename(self, name: str) -> str:
        name = re.sub(r'[\\/:*?"<>|]', "", name)
        name = name.strip(". ")
        return name[:120] if len(name) > 120 else name

    def _build_frontmatter(self, paper: dict) -> str:
        tags = paper.get("tags", [])
        tag_str = "\n".join(f"  - {t}" for t in tags) if tags else "  - paper"
        authors_list = [a.strip() for a in paper.get("authors", "").split(",") if a.strip()]
        authors_yaml = "\n".join(f'  - "{a}"' for a in authors_list)

        return f"""---
title: "{paper.get('title', '').replace('"', "'")}"
authors:
{authors_yaml}
year: {paper.get('year', '')}
publication: "{paper.get('publication', '').replace('"', "'")}"
doi: "{paper.get('doi', '')}"
url: "{paper.get('url', '')}"
item_type: {paper.get('item_type', '')}
zotero_key: {paper.get('key', '')}
tags:
{tag_str}
  - zotero
date_added: {datetime.now().strftime('%Y-%m-%d')}
---"""

    def _build_annotations_section(self, annotations: list[dict],
                                   paper_key: str = "") -> str:
        if not annotations:
            return ""

        color_emoji = {
            "#ffd400": "🟡", "#ff6666": "🔴", "#5fb236": "🟢",
            "#2ea8e5": "🔵", "#a28ae5": "🟣", "#e56eee": "🩷",
            "#f19837": "🟠", "#aaaaaa": "⚫",
        }

        lines = ["\n---\n\n## 📎 원본 주석 (Zotero Annotations)\n"]
        for ann in annotations:
            ann_type = ann.get("type", "")
            text     = ann.get("text", "").strip()
            comment  = ann.get("comment", "").strip()
            page     = ann.get("page", "")
            color    = ann.get("color", "").lower()
            emoji    = color_emoji.get(color, "📌")
            tags     = ann.get("tags", [])
            ann_key  = ann.get("key", "")

            page_info = f"p.{page}" if page else ""

            if ann_type == "image":
                img_filename = f"{paper_key}_{ann_key}.png" if paper_key and ann_key else f"{ann_key}.png"
                lines.append(f"> [!abstract] 이미지 캡처 {f'`{page_info}`' if page_info else ''}")
                lines.append(f"> ![[{img_filename}]]")
                lines.append("")
                if comment:
                    lines.append(f"**💬 메모:** {comment}\n")

            elif ann_type == "note":
                lines.append(f"> [!note] 노트\n> {text}\n")

            elif ann_type in ("highlight", "underline"):
                meta = f" `{page_info}`" if page_info else ""
                lines.append(f"> [!quote]{meta}\n> {text}\n")
                if comment:
                    lines.append(f"**💬 메모:** {comment}\n")
                if tags:
                    lines.append(" ".join(f"#{t}" for t in tags) + "\n")

            else:
                if text:
                    lines.append(f"- {emoji} {text}")
                if comment:
                    lines.append(f"  - 💬 {comment}")
                lines.append("")

        return "\n".join(lines)

    def _save_images(self, annotations: list[dict], paper_key: str) -> int:
        """image 타입 annotation의 PNG를 attachments 폴더에 저장합니다."""
        saved = 0
        for ann in annotations:
            if ann.get("type") != "image":
                continue
            img_bytes = ann.get("image")
            if not img_bytes:
                continue
            ann_key = ann.get("key", "")
            filename = f"{paper_key}_{ann_key}.png" if ann_key else None
            if not filename:
                continue
            self.attach_dir.mkdir(parents=True, exist_ok=True)
            img_path = self.attach_dir / filename
            img_path.write_bytes(img_bytes)
            saved += 1
        return saved

    def save(self, paper: dict, summary: str, annotations: list[dict]) -> Path:
        paper_key = paper.get("key", "")
        title     = paper.get("title", "Untitled")
        year      = paper.get("year", "")
        filename  = self._sanitize_filename(
            f"{year} - {title}" if year and year != "N/A" else title
        )
        filepath = self.papers_dir / f"{filename}.md"

        counter = 1
        while filepath.exists():
            filepath = self.papers_dir / f"{filename} ({counter}).md"
            counter += 1

        filepath.parent.mkdir(parents=True, exist_ok=True)

        self._save_images(annotations, paper_key)

        frontmatter         = self._build_frontmatter(paper)
        annotations_section = self._build_annotations_section(annotations, paper_key)
        abstract            = paper.get("abstract", "")
        abstract_section    = f"\n## 📄 초록\n\n{abstract}\n" if abstract else ""

        content = f"""{frontmatter}

# {title}

{abstract_section}
---

{summary}
{annotations_section}"""

        filepath.write_text(content, encoding="utf-8")
        return filepath

    def preview(self, paper: dict, summary: str, annotations: list[dict]) -> str:
        paper_key           = paper.get("key", "")
        frontmatter         = self._build_frontmatter(paper)
        annotations_section = self._build_annotations_section(annotations, paper_key)
        abstract            = paper.get("abstract", "")
        abstract_section    = f"\n## 📄 초록\n\n{abstract}\n" if abstract else ""
        title               = paper.get("title", "Untitled")

        return f"""{frontmatter}

# {title}

{abstract_section}
---

{summary}
{annotations_section}"""
