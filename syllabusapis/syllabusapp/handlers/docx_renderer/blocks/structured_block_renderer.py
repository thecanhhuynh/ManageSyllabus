from abc import ABC, abstractmethod

from docx import Document

from handlers.docx_utils import ReferenceCode
from handlers.renderers.renderer_factory import SubRendererFactory
from syllabuses.models import Syllabus, TemplateBlock

from ..credit_manager import CreditManager
from ..lecturer_manager import LecturerManager
from ..style_manager import StyleManager
from ..table_manager import TableManager
from ..xml_helpers import _append_xml_to_body, _extract_styles

_POST_RENDER_MANAGERS = {
    ReferenceCode.LECTURER_INFO: LecturerManager,
    ReferenceCode.CREDIT: CreditManager,
}


class BaseStructuredBlockRenderer(ABC):

    def render(
        self,
        processor,
        doc: Document,
        block: TemplateBlock,
        data_context: dict,
        sub_sections_map: dict,
        block_layout: dict | None = None,
        custom_columns: list[dict] | None = None,
        object_ids: list[str] | None = None,
        target_table_index: int = 0,
        table_code: str | None = None,
        syllabus: Syllabus | None = None,
        sub_position: int | None = None,
    ) -> None:
        code = (block.config or {}).get("code") or block.code
        resolved_code = table_code or (block.config or {}).get("table_code") or code
        prep = self._prepare(
            processor, doc, block, code, resolved_code, data_context, sub_sections_map, syllabus
        )
        if prep is None:
            return

        named_styles = (block_layout or {}).get("named_styles", {})
        title_style, content_style = _extract_styles(block.style_config)
        self._propagate_spacing(title_style, content_style)
        indent_left = (block.config or {}).get("indent_left")
        para_content_style = dict(content_style)
        if indent_left is not None:
            title_style["indent_left"] = indent_left
            para_content_style["indent_left"] = indent_left

        col_count = self._estimate_col_count(processor, block, resolved_code, custom_columns, prep)
        use_landscape = processor._should_use_landscape(block, resolved_code, col_count=col_count)
        if use_landscape:
            processor._add_landscape_section(doc)

        try:
            self._render_header(
                processor, doc, block, sub_position, named_styles, title_style, para_content_style
            )
            label_overrides = (block_layout or {}).get("label_overrides", {})
            new_paras, target_tables = self._render_body(
                processor=processor,
                doc=doc,
                block=block,
                code=code,
                resolved_code=resolved_code,
                data_context=data_context,
                custom_columns=custom_columns,
                object_ids=object_ids,
                target_table_index=target_table_index,
                syllabus=syllabus,
                label_overrides=label_overrides,
                prep=prep,
            )
            self._finalize_formatting(
                processor=processor,
                doc=doc,
                block=block,
                block_layout=block_layout,
                content_style=content_style,
                para_content_style=para_content_style,
                named_styles=named_styles,
                custom_columns=custom_columns,
                use_landscape=use_landscape,
                new_paras=new_paras,
                target_tables=target_tables,
            )
        finally:
            if use_landscape:
                processor._restore_portrait_section(doc)

    @staticmethod
    def _propagate_spacing(title_style: dict, content_style: dict | None) -> None:
        if not content_style:
            return
        for key in ("space_before_pt", "space_after_pt", "line_spacing"):
            if title_style.get(key) is None and content_style.get(key) is not None:
                title_style[key] = content_style[key]

    @staticmethod
    def _render_header(
        processor, doc, block, sub_position, named_styles, title_style, content_style
    ) -> None:
        is_unnumbered = str((block.config or {}).get("numbering_mode") or "auto").lower() == "none"
        heading_text = processor._format_sub_heading_text(
            block.name,
            None if is_unnumbered else sub_position,
        )
        StyleManager._render_heading(doc, heading_text, named_styles, title_style)
        processor._render_intro_text(doc, block.config, content_style, named_styles)

    @staticmethod
    def _finalize_formatting(
        processor,
        doc,
        block,
        block_layout,
        content_style,
        para_content_style,
        named_styles,
        custom_columns,
        use_landscape,
        new_paras,
        target_tables,
    ) -> None:
        if new_paras:
            StyleManager._format_paragraphs(new_paras, para_content_style, named_styles)
        if not target_tables:
            return
        StyleManager._format_tables(
            target_tables,
            block,
            block_layout,
            content_style,
            custom_columns=custom_columns,
            is_landscape=use_landscape,
            printable_width=processor._get_current_printable_width(doc),
        )

    @abstractmethod
    def _prepare(self, processor, doc, block, code, resolved_code, data_context, sub_sections_map, syllabus):
        pass

    @abstractmethod
    def _estimate_col_count(self, processor, block, resolved_code, custom_columns, prep) -> int:
        pass

    @abstractmethod
    def _render_body(self, **kwargs) -> tuple[list, list]:
        pass


class ReferenceBlockRenderer(BaseStructuredBlockRenderer):
    """Concrete renderer cho block dạng Reference (dữ liệu hệ thống)."""

    def _prepare(self, processor, doc, block, code, resolved_code, data_context, sub_sections_map, syllabus):
        raw_sub = sub_sections_map.get(code)
        if not raw_sub:
            sub_section = {"type": "reference", "code": code, "reference_data": data_context.get(code)}
        else:
            sub_section = dict(raw_sub)
        sub_section["_block_config"] = dict(block.config or {})
        return sub_section

    def _estimate_col_count(self, processor, block, resolved_code, custom_columns, prep) -> int:
        return processor._estimate_reference_col_count(block, resolved_code, custom_columns)

    def _render_body(
        self,
        processor,
        doc,
        block,
        code,
        resolved_code,
        data_context,
        custom_columns,
        object_ids,
        target_table_index,
        syllabus,
        label_overrides,
        prep,
    ) -> tuple[list, list]:
        paras_before, tables_before = len(doc.paragraphs), len(doc.tables)
        prep["_para_start_idx"] = paras_before
        prep["_table_start_idx"] = tables_before
        for renderer in SubRendererFactory.get_renderers(prep):
            renderer.render(doc, prep, data_context)

        new_paras = doc.paragraphs[paras_before:]
        new_tables = doc.tables[tables_before:]

        post_manager = _POST_RENDER_MANAGERS.get(code)
        if post_manager is not None:
            new_paras, new_tables = post_manager.render(
                doc,
                block,
                prep,
                new_paras,
                new_tables,
                custom_columns=custom_columns,
                syllabus=syllabus,
                label_overrides=label_overrides,
            )

        if custom_columns and new_tables:
            TableManager._apply_custom_columns(
                new_tables, custom_columns, block, syllabus,
                object_ids, target_table_index, resolved_code,
            )

        target_tables = self._resolve_credit_fallback_tables(
            doc, block, code, new_tables, target_table_index
        )
        if label_overrides and target_tables:
            for tbl in target_tables:
                TableManager._apply_label_overrides_to_table(
                    tbl, resolved_code, label_overrides, block_config=block.config
                )
        return new_paras, target_tables

    @staticmethod
    def _resolve_credit_fallback_tables(doc, block, code, new_tables, target_table_index):
        if new_tables or code != ReferenceCode.CREDIT:
            return new_tables
        is_credit_table = str((block.config or {}).get("display_type", "TABLE")).upper() == "TABLE"
        if is_credit_table and target_table_index < len(doc.tables):
            return [doc.tables[target_table_index]]
        return new_tables


class TableBlockRenderer(BaseStructuredBlockRenderer):
    """Concrete renderer cho block dạng Table (bảng tự thiết kế theo schema)."""

    def _prepare(self, processor, doc, block, code, resolved_code, data_context, sub_sections_map, syllabus):
        schema = processor._resolve_table_schema(block, resolved_code, sub_sections_map, syllabus)
        if not schema:
            if block.xml_template and "<w:tbl" in block.xml_template:
                _append_xml_to_body(doc, block.xml_template)
            return None
        return schema

    def _estimate_col_count(self, processor, block, resolved_code, custom_columns, prep) -> int:
        raw_cols = prep.get("columns") or []
        has_row_title = bool(
            prep.get("firstColumnHeader")
            or any(isinstance(r, dict) and "rowTitle" in r for r in (prep.get("rows") or []))
        )
        return len(raw_cols) + (1 if has_row_title else 0) + len(custom_columns or [])

    def _render_body(
        self,
        processor,
        doc,
        block,
        code,
        resolved_code,
        data_context,
        custom_columns,
        object_ids,
        target_table_index,
        syllabus,
        label_overrides,
        prep,
    ) -> tuple[list, list]:
        table = processor._create_dynamic_table(doc, prep, data_context, label_overrides, resolved_code)
        if not table:
            return [], []
        if custom_columns:
            TableManager._apply_custom_columns(
                [table], custom_columns, block, syllabus,
                object_ids, 0, resolved_code,
            )
        if label_overrides:
            TableManager._apply_label_overrides_to_table(table, resolved_code, label_overrides)
        return [], [table]
