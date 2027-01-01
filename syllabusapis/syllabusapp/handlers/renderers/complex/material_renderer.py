import re
from docx import Document
from handlers.docx_renderer.lecturer_manager import resolve_bullet_prefix
from handlers.renderers.base_sub_renderer import BaseSubRenderer

TEXTBOOK_HEADING_RE = re.compile(r"^[•\-\*\da-zA-Z\.\s]*(giáo trình|textbooks)\b", re.IGNORECASE)
REFERENCE_HEADING_RE = re.compile(
    r"^[•\-\*\da-zA-Z\.\s]*(tài liệu tham khảo|other materials)\b", re.IGNORECASE
)


class MaterialSubRenderer(BaseSubRenderer):

    def can_render(self, sub_section: dict) -> bool:
        if not isinstance(sub_section, dict):
            return False
        code = (sub_section.get("code") or "").strip().lower()
        return code in {"learning_material", "learning_materials"}

    def render(self, doc: Document, sub_section: dict, context: dict) -> None:
        ref_data = sub_section.get("reference_data")
        if not ref_data or not isinstance(ref_data, list):
            return

        block_cfg = sub_section.get("_block_config") or {}
        list_bullet = block_cfg.get("list_bullet", "bullet")
        list_indent_pt = block_cfg.get("list_indent_pt") or 0
        group_italic = bool(block_cfg.get("group_italic", False))
        group_bold = block_cfg.get("group_bold")
        if group_bold is None:
            group_bold = not group_italic

        start_idx = max(0, int(sub_section.get("_para_start_idx") or 0))
        groups = self._categorize_material_groups(ref_data, block_cfg)
        if isinstance(context, dict):
            context["_material_index_map"] = self.build_material_index_map(ref_data)

        item_counter = 1
        for g_idx, (title, items, heading_re) in enumerate(groups, start=1):
            if not items:
                continue
            if heading_re and self._update_existing_section(
                doc, start_idx, heading_re, items, start_num=item_counter
            ):
                item_counter += len(items)
                continue
            self._create_section(
                doc,
                title,
                items,
                start_num=item_counter,
                list_bullet=list_bullet,
                group_index=g_idx,
                group_italic=group_italic,
                group_bold=bool(group_bold),
                list_indent_pt=list_indent_pt,
            )
            item_counter += len(items)

    @classmethod
    def _categorize_material_groups(
        cls, items: list, block_cfg: dict | None = None
    ) -> list[tuple[str, list[str], re.Pattern | None]]:
        cfg = block_cfg or {}
        textbooks, refs, software = [], [], []
        other_groups: dict[str, list[str]] = {}

        for it in items:
            name = (it.get("name") or "").strip()
            if not name:
                continue
            type_obj = it.get("type_material") or {}
            raw_type = (type_obj.get("name") or "").strip() if isinstance(type_obj, dict) else ""
            lower_type = raw_type.lower()
            if "giáo trình" in lower_type or "textbook" in lower_type:
                textbooks.append(name)
            elif "phần mềm" in lower_type or "software" in lower_type:
                software.append(name)
            elif not raw_type or "tham khảo" in lower_type or "other" in lower_type or "reference" in lower_type:
                refs.append(name)
            else:
                other_groups.setdefault(raw_type, []).append(name)

        result: list[tuple[str, list[str], re.Pattern | None]] = [
            (cfg.get("textbook_label") or "Giáo trình / Textbooks", textbooks, TEXTBOOK_HEADING_RE),
            (cfg.get("reference_label") or "Tài liệu tham khảo / Other Materials", refs, REFERENCE_HEADING_RE),
            (cfg.get("software_label") or "Phần mềm/Software", software, None),
        ]
        for grp_name, grp_items in other_groups.items():
            result.append((grp_name, grp_items, None))

        extra_groups = cfg.get("custom_groups") or []
        for grp in extra_groups:
            if not isinstance(grp, dict):
                continue
            g_title = str(grp.get("title") or "").strip()
            g_items = [str(x).strip() for x in (grp.get("items") or []) if str(x).strip()]
            if g_title and g_items:
                result.append((g_title, g_items, None))
        return result

    @staticmethod
    def _categorize_materials(items: list) -> tuple[list[str], list[str]]:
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

    @classmethod
    def build_material_index_map(cls, items: list | None) -> dict[str, int]:
        if not items or not isinstance(items, list):
            return {}
        textbooks, refs = [], []
        for it in items:
            if not isinstance(it, dict):
                continue
            name = (it.get("name") or "").strip()
            if not name:
                continue
            type_obj = it.get("type_material") or {}
            type_name = type_obj.get("name", "").lower() if isinstance(type_obj, dict) else ""
            if "giáo trình" in type_name or "textbook" in type_name:
                textbooks.append(it)
            else:
                refs.append(it)

        index_map: dict[str, int] = {}
        for idx, it in enumerate(textbooks + refs, start=1):
            mat_id = it.get("id")
            if mat_id is not None:
                index_map[f"id:{mat_id}"] = idx
            name = (it.get("name") or "").strip().lower()
            if name and f"name:{name}" not in index_map:
                index_map[f"name:{name}"] = idx
        return index_map

    @staticmethod
    def _update_existing_section(
        doc: Document,
        start_idx: int,
        heading_pattern: re.Pattern,
        items: list[str],
        start_num: int = 1,
    ) -> bool:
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
                lines = [f"[{i}]. {name}" for i, name in enumerate(items, start=start_num)]
                paragraphs[idx + 1].text = "\n".join(lines)
            return True
        return False

    @staticmethod
    def _create_section(
        doc: Document,
        title: str,
        items: list[str],
        start_num: int = 1,
        list_bullet: str = "bullet",
        group_index: int = 1,
        group_italic: bool = False,
        group_bold: bool = True,
        list_indent_pt: float = 0,
    ) -> None:
        from handlers.docx_renderer.blocks.base_post_render_strategy import (
            BasePostRenderStrategy,
        )

        prefix = resolve_bullet_prefix(list_bullet, group_index)
        suffix = "" if list_bullet in ("alpha_lower", "alpha_upper") else ":"
        p = doc.add_paragraph()
        BasePostRenderStrategy._apply_list_indent(p._p, list_indent_pt)
        run = p.add_run(f"{prefix}{title}{suffix}")
        run.bold = group_bold
        run.italic = group_italic
        for i, name in enumerate(items, start=start_num):
            item_p = doc.add_paragraph(f"[{i}]. {name}")
            BasePostRenderStrategy._apply_list_indent(item_p._p, list_indent_pt)
