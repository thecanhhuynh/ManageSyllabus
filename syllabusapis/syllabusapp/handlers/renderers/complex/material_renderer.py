"""
handlers/renderers/complex/material_renderer.py

Sub-Renderer xử lý mục Học liệu (Textbooks & Learning Materials).
"""

import re
from docx import Document
from handlers.renderers.base_sub_renderer import BaseSubRenderer

TEXTBOOK_HEADING_RE = re.compile(r"^[•\-\*\d\.\s]*(giáo trình|textbooks)\b", re.IGNORECASE)
REFERENCE_HEADING_RE = re.compile(
    r"^[•\-\*\d\.\s]*(tài liệu tham khảo|other materials)\b", re.IGNORECASE
)


class MaterialSubRenderer(BaseSubRenderer):
    """Điền danh mục Sách giáo trình và Sách tham khảo vào phần Học liệu."""

    def can_render(self, sub_section: dict) -> bool:
        """Kiểm tra tiểu mục có phải danh mục học liệu không."""
        if not isinstance(sub_section, dict):
            return False
        code = (sub_section.get("code") or "").strip().lower()
        return code in {"learning_material", "learning_materials"}

    def render(self, doc: Document, sub_section: dict, context: dict) -> None:
        """Render danh mục giáo trình và tài liệu tham khảo."""
        ref_data = sub_section.get("reference_data")
        if not ref_data or not isinstance(ref_data, list):
            return

        start_idx = max(0, int(sub_section.get("_para_start_idx") or 0))
        textbooks, refs = self._categorize_materials(ref_data)

        if textbooks and not self._update_existing_section(
            doc, start_idx, TEXTBOOK_HEADING_RE, textbooks
        ):
            self._create_section(doc, "Giáo trình / Textbooks", textbooks)

        if refs and not self._update_existing_section(
            doc, start_idx, REFERENCE_HEADING_RE, refs
        ):
            self._create_section(doc, "Tài liệu tham khảo / Other Materials", refs)

    @staticmethod
    def _categorize_materials(items: list) -> tuple[list[str], list[str]]:
        """Phân loại học liệu thành giáo trình và tài liệu tham khảo."""
        textbooks, refs = [], []
        for it in items:
            name = (it.get("name") or "").strip()
            if not name:
                continue
            type_obj = it.get("type_material") or {}
            type_name = type_obj.get("name", "").lower() if isinstance(type_obj, dict) else ""
            if "giáo trình" in type_name or "textbook" in type_name:
                textbooks.append(name)
            else:
                refs.append(name)
        return textbooks, refs

    @staticmethod
    def _update_existing_section(
        doc: Document,
        start_idx: int,
        heading_pattern: re.Pattern,
        items: list[str],
    ) -> bool:
        """Cập nhật danh sách học liệu vào mục tương ứng có sẵn."""
        if not items:
            return True
        paragraphs = doc.paragraphs
        for idx in range(start_idx, len(paragraphs)):
            text = paragraphs[idx].text.strip()
            if not text or len(text) > 100:
                continue
            if not heading_pattern.match(text):
                continue
            if idx + 1 < len(paragraphs):
                lines = [f"[{i}]. {name}" for i, name in enumerate(items, start=1)]
                paragraphs[idx + 1].text = "\n".join(lines)
            return True
        return False

    @staticmethod
    def _create_section(doc: Document, title: str, items: list[str]) -> None:
        """Tạo mới tiêu đề và danh sách học liệu trong tài liệu."""
        p = doc.add_paragraph()
        p.add_run(f"• {title}:").bold = True
        for i, name in enumerate(items, start=1):
            doc.add_paragraph(f"[{i}]. {name}")
