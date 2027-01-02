from abc import ABC, abstractmethod

from docx import Document
from lxml import etree

from handlers.docx_utils import resolve_bullet_prefix, wtag
from handlers.docx_renderer.table_manager import TableManager
from syllabuses.models import Syllabus


class BasePostRenderStrategy(ABC):
    @abstractmethod
    def render(
        self,
        doc: Document,
        sub_section: dict,
        new_paras: list,
        new_tables: list,
        custom_columns: list[dict] | None = None,
        syllabus: Syllabus | None = None,
        label_overrides: dict | None = None,
    ) -> tuple[list, list]:
        pass

    @staticmethod
    def _clear_previous_elements(new_paras: list, new_tables: list) -> None:
        for tbl in new_tables:
            tbl._element.getparent().remove(tbl._element)
        for para in new_paras:
            para._element.getparent().remove(para._element)

    @staticmethod
    def _extract_custom_items(
        custom_columns: list[dict] | None,
        syllabus: Syllabus | None,
        object_id,
        skip_empty: bool = False,
    ) -> list[tuple[str, str]]:
        if not custom_columns:
            return []
        items = []
        target_id = str(object_id or 1)
        is_preview = syllabus is None
        for col in custom_columns:
            label = col.get("column_label") or col.get("column_key") or "Tùy biến"
            val = TableManager._resolve_custom_value(col, syllabus, target_id)
            if skip_empty and not is_preview and not val:
                continue
            display_val = str(val) if val else ("-" if is_preview else "")
            items.append((label, display_val))
        return items

    @staticmethod
    def _apply_list_indent(p_el, list_indent_pt: float = 0) -> None:
        try:
            indent_val = float(list_indent_pt or 0)
        except (TypeError, ValueError):
            return
        if indent_val <= 0:
            return
        p_pr = p_el.find(wtag("pPr"))
        if p_pr is None:
            p_pr = etree.Element(wtag("pPr"))
            p_el.insert(0, p_pr)
        ind = p_pr.find(wtag("ind"))
        if ind is None:
            ind = etree.SubElement(p_pr, wtag("ind"))
        ind.set(wtag("left"), str(int(round(indent_val * 20))))

    @classmethod
    def _render_bullet_items(
        cls,
        doc: Document,
        items: list[tuple[str, str]],
        list_bullet: str = "bullet",
        label_bold: bool = True,
        list_indent_pt: float = 0,
    ) -> list:
        created_paras = []
        for idx, (label, val) in enumerate(items, start=1):
            para = doc.add_paragraph()
            cls._apply_list_indent(para._p, list_indent_pt)
            prefix = resolve_bullet_prefix(list_bullet, idx)
            if prefix:
                para.add_run(prefix)
            run_label = para.add_run(f"{label}: ")
            run_label.bold = label_bold
            para.add_run(str(val))
            created_paras.append(para)
        return created_paras
