import copy
import io
import logging
from types import SimpleNamespace
from docx import Document
from docx.shared import Cm

from handlers.docx_utils import get_or_add_xml, wtag
from handlers.header_footer_renderer import HeaderFooterRenderer
from syllabuses.models import Syllabus, TemplateBlock, TemplateSyllabus, CustomColumn

from .xml_helpers import (
    _append_xml_to_body,
    _apply_style_to_xml,
    _apply_run_style,
    _extract_styles,
    _override_xml_title_label,
    _toggle_xml_element,
)
from .block_processor import BlockProcessor
from .style_manager import StyleManager
from .table_manager import TableManager

logger = logging.getLogger(__name__)

DEFAULT_PAGE_WIDTH_CM = 21.0
DEFAULT_PAGE_HEIGHT_CM = 29.7
DEFAULT_TOP_MARGIN_CM = 2.22
DEFAULT_BOTTOM_MARGIN_CM = 2.54
DEFAULT_LEFT_MARGIN_CM = 2.54
DEFAULT_RIGHT_MARGIN_CM = 1.91


def _to_roman(n: int) -> str:
    if n <= 0:
        return str(n)
    val_map = (
        (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
        (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
        (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")
    )
    result = []
    for val, numeral in val_map:
        while n >= val:
            result.append(numeral)
            n -= val
    return "".join(result)


class ShellDocxRenderer:

    _apply_run_style = staticmethod(_apply_run_style)
    _apply_style_to_xml = staticmethod(_apply_style_to_xml)
    _extract_styles = staticmethod(_extract_styles)
    _toggle_xml_element = staticmethod(_toggle_xml_element)
    _resolve_column_keys = staticmethod(TableManager._resolve_column_keys)
    _format_paragraphs = staticmethod(StyleManager._format_paragraphs)
    _format_tables = staticmethod(StyleManager._format_tables)
    _render_block = staticmethod(BlockProcessor._render_block)

    def __init__(self):
        self.header_footer_renderer = HeaderFooterRenderer()

    @staticmethod
    def load_full_syllabus(syllabus_id: int | None):
        if not syllabus_id:
            return None
        return (
            Syllabus.objects.select_related(
                "subject__credit",
                "faculty",
                "lecturer__user",
                "lecturer__faculty",
                "approved_by",
                "template",
            )
            .prefetch_related(
                "training_programs",
                "main_sections__sub_sections__textsubsection",
                "main_sections__sub_sections__selectionsubsection__attribute_group",
                "main_sections__sub_sections__selectionsubsection__selected_values__attribute_group",
                "main_sections__sub_sections__referencesubsection",
                "main_sections__sub_sections__tablesubsection",
            )
            .filter(id=syllabus_id)
            .first()
        )

    @classmethod
    def render_syllabus_docx(
        cls,
        template: TemplateSyllabus,
        syllabus: Syllabus | None = None,
        data_context: dict | None = None,
        block_layout_override: dict | None = None,
        ensure_synced: bool = True,
    ) -> io.BytesIO:
        if not template:
            raise ValueError("Đề cương chưa gắn với đề cương mẫu.")
        if ensure_synced and not template.blocks.filter(is_active=True).exists():
            from services.template.template_block_sync_service import TemplateBlockSyncService
            TemplateBlockSyncService.sync_blocks_for_template(template)
        return cls().render(
            template=template,
            syllabus=syllabus,
            data_context=data_context,
            block_layout_override=block_layout_override,
        )

    def render(
        self,
        template: TemplateSyllabus,
        syllabus: Syllabus | None = None,
        data_context: dict | None = None,
        block_layout_override: dict | None = None,
    ) -> io.BytesIO:
        doc = self._create_base_document()
        block_layout = block_layout_override or (template.block_layout or {})
        data_ctx = dict(data_context or {})
        sub_sections_map = self._extract_sub_sections(syllabus)

        if not syllabus and not data_ctx:
            from handlers.sample_data import build_sample_context
            blocks = list(TemplateBlock.objects.filter(template=template, is_active=True))
            data_ctx, sub_sections_map = build_sample_context(blocks=blocks)
        elif not data_ctx and syllabus:
            try:
                from handlers.data_mapper import SyllabusDataMapper
                data_ctx = SyllabusDataMapper(syllabus).build()
            except Exception:
                data_ctx = {}

        if not sub_sections_map and isinstance(data_ctx.get("sub_sections_map"), dict):
            sub_sections_map = data_ctx.get("sub_sections_map")

        self._preload_reference_index_maps(data_ctx, sub_sections_map)

        hf_config = block_layout.get("header_footer") if isinstance(block_layout, dict) else None
        header_cfg = hf_config.get("header") if hf_config else None
        footer_cfg = hf_config.get("footer") if hf_config else None

        self.header_footer_renderer.render_header(doc, header_cfg)

        self._render_all_blocks(
            doc, template, data_ctx, block_layout, sub_sections_map, syllabus
        )

        self.header_footer_renderer.render_footer(doc, footer_cfg, syllabus=syllabus)
        self.header_footer_renderer.render_page_number_footer(doc, hf_config)
        self._enable_update_fields_on_open(doc)

        output_buffer = io.BytesIO()
        doc.save(output_buffer)
        output_buffer.seek(0)

        if block_layout and block_layout.get("named_styles"):
            try:
                from handlers.styles_xml_injector import StylesXmlInjector
                return StylesXmlInjector.inject(output_buffer.getvalue(), block_layout)
            except Exception:
                pass

        return output_buffer

    @staticmethod
    def _preload_reference_index_maps(data_ctx: dict, sub_sections_map: dict) -> None:
        if not isinstance(sub_sections_map, dict):
            return
        clo_sub = sub_sections_map.get("course_learning_outcomes")
        if isinstance(clo_sub, dict) and isinstance(clo_sub.get("reference_data"), list):
            from handlers.renderers.complex.clo_renderer import CLOSubRenderer
            data_ctx["_clo_index_map"] = CLOSubRenderer.build_clo_index_map(
                clo_sub["reference_data"]
            )
        mat_sub = sub_sections_map.get("learning_material")
        if isinstance(mat_sub, dict) and isinstance(mat_sub.get("reference_data"), list):
            from handlers.renderers.complex.material_renderer import MaterialSubRenderer
            data_ctx["_material_index_map"] = MaterialSubRenderer.build_material_index_map(
                mat_sub["reference_data"]
            )

    @staticmethod
    def _load_template_custom_columns(template: TemplateSyllabus) -> dict[str, list[dict]]:
        if not template:
            return {}
        cols = CustomColumn.objects.filter(
            template=template,
            is_active=True,
        ).order_by("table_code", "position", "id").values(
            "table_code", "column_key", "column_label",
            "column_type", "default_value", "level",
        )
        grouped = {}
        for col in cols:
            grouped.setdefault(col["table_code"], []).append(dict(col))
        return grouped

    def _render_all_blocks(
        self,
        doc: Document,
        template: TemplateSyllabus,
        data_ctx: dict,
        block_layout: dict,
        sub_sections_map: dict,
        syllabus: Syllabus | None,
    ) -> None:
        main_sections = template.main_sections.all().order_by("position")
        blocks = list(TemplateBlock.objects.filter(template=template, is_active=True))
        block_by_sub_id = {b.sub_section_id: b for b in blocks if b.sub_section_id}
        block_by_code = {b.config.get("code") or b.code: b for b in blocks}
        block_by_name = {b.name: b for b in blocks}
        custom_cols = self._load_template_custom_columns(template)
        draft_styles = (block_layout or {}).get("block_styles", {}) if isinstance(block_layout, dict) else {}
        draft_configs = (block_layout or {}).get("block_configs", {}) if isinstance(block_layout, dict) else {}
        preview_sections = (block_layout or {}).get("preview_sections") if isinstance(block_layout, dict) else None

        if isinstance(preview_sections, list):
            self._render_preview_sections(
                doc, preview_sections, block_by_sub_id, block_by_code, block_by_name,
                data_ctx, block_layout, sub_sections_map, custom_cols,
                syllabus, draft_styles, draft_configs,
            )
            return

        if not main_sections.exists():
            counter = 0
            for block in sorted(blocks, key=lambda item: item.position):
                sub_pos, counter = self._next_sub_position(block, draft_configs, counter)
                self._render_styled_block(
                    doc, block, data_ctx, block_layout, sub_sections_map,
                    custom_cols, syllabus, draft_styles, sub_pos,
                    draft_configs=draft_configs,
                )
            return

        for ms in main_sections:
            self._render_main_section_header(doc, ms, block_layout)
            counter = 0
            for sub in ms.sub_sections.all().order_by("position"):
                block = (
                    block_by_sub_id.get(sub.id)
                    or block_by_code.get(sub.code)
                    or block_by_name.get(sub.name)
                )
                if not block or not block.is_active:
                    continue
                sub_pos, counter = self._next_sub_position(block, draft_configs, counter)
                self._render_styled_block(
                    doc, block, data_ctx, block_layout, sub_sections_map,
                    custom_cols, syllabus, draft_styles, sub_pos,
                    draft_configs=draft_configs,
                )

    @staticmethod
    def _next_sub_position(block: TemplateBlock, draft_configs: dict | None, counter: int) -> tuple[int | None, int]:
        cfg = block.config or {}
        draft_cfg = (draft_configs or {}).get(block.code) or (draft_configs or {}).get(cfg.get("code")) or {}
        numbering_mode = str(draft_cfg.get("numbering_mode") or cfg.get("numbering_mode") or "auto").strip().lower()
        if numbering_mode == "none":
            return None, counter
        return counter + 1, counter + 1

    def _render_preview_sections(
        self,
        doc: Document,
        preview_sections: list[dict],
        block_by_sub_id: dict,
        block_by_code: dict,
        block_by_name: dict,
        data_ctx: dict,
        block_layout: dict,
        sub_sections_map: dict,
        custom_cols: dict,
        syllabus: Syllabus | None,
        draft_styles: dict,
        draft_configs: dict,
    ) -> None:
        for idx, ms_data in enumerate(preview_sections, start=1):
            ms_obj = SimpleNamespace(
                id=ms_data.get("id"),
                code=ms_data.get("code") or "",
                name=ms_data.get("name") or "",
                position=ms_data.get("position") or idx,
            )
            self._render_main_section_header(doc, ms_obj, block_layout)
            counter = 0
            for sub_data in (ms_data.get("sub_sections") or []):
                sub_id = sub_data.get("id")
                block = (
                    block_by_sub_id.get(sub_id)
                    or block_by_code.get(sub_data.get("code"))
                    or block_by_name.get(sub_data.get("name"))
                )
                if not block or not block.is_active:
                    continue
                sub_pos, counter = self._next_sub_position(block, draft_configs, counter)
                self._render_styled_block(
                    doc, block, data_ctx, block_layout, sub_sections_map,
                    custom_cols, syllabus, draft_styles, sub_pos,
                    draft_configs=draft_configs,
                    sub_name_override=(sub_data.get("name") or "").strip() or None,
                )

    def _render_styled_block(
        self,
        doc: Document,
        block: TemplateBlock,
        data_ctx: dict,
        block_layout: dict,
        sub_sections_map: dict,
        custom_cols: dict,
        syllabus: Syllabus | None,
        draft_styles: dict,
        sub_pos: int | None,
        draft_configs: dict | None = None,
        sub_name_override: str | None = None,
    ) -> None:
        temp_block = copy.copy(block)
        if sub_name_override and sub_name_override != (block.name or "").strip():
            temp_block.name = sub_name_override
            if temp_block.block_type in ("text", "selection") and temp_block.xml_template:
                temp_block.xml_template = _override_xml_title_label(
                    temp_block.xml_template, sub_name_override
                )
        if block.code in draft_styles:
            temp_block.style_config = draft_styles[block.code] or {}
        else:
            temp_block.style_config = block.style_config or {}
        cfg = block.config or {}
        draft_cfg = (draft_configs or {}).get(block.code) or (draft_configs or {}).get(cfg.get("code"))
        if draft_cfg:
            temp_block.config = {**cfg, **draft_cfg}
        t_code = (temp_block.config or {}).get("table_code") or (temp_block.config or {}).get("code") or temp_block.code.lower()
        BlockProcessor._render_block(
            doc, temp_block, data_ctx, block_layout, sub_sections_map,
            custom_columns=custom_cols.get(t_code, []),
            table_code=t_code, syllabus=syllabus,
            sub_position=sub_pos,
        )

    def _render_main_section_header(
        self, doc: Document, main_section, block_layout: dict | None = None
    ) -> None:
        pos = getattr(main_section, "position", 1) or 1
        roman = _to_roman(pos)
        ms_name = (main_section.name or "").strip()

        b_layout = block_layout if isinstance(block_layout, dict) else {}
        main_styles = b_layout.get("main_sections_style", {})
        custom_style = main_styles.get(str(main_section.id)) or main_styles.get(main_section.id) or {}
        fallback = b_layout.get("named_styles", {}).get("SYLLABUS_HEADING_1") or {}
        effective = {**fallback, **custom_style}
        if "bold" not in effective:
            effective["bold"] = True
        if "keep_with_next" not in effective:
            effective["keep_with_next"] = True
        effective.setdefault("space_before_pt", 6)
        effective.setdefault("space_after_pt", 4)
        effective.setdefault("line_spacing", 1.15)
        color_val = effective.get("color")
        if not color_val or str(color_val).upper() == "AUTO":
            effective["color"] = "000000"

        body_label = ms_name[len(f"{roman}."):].strip() if ms_name.startswith(f"{roman}.") else ms_name
        xml_header = (
            '<w:p><w:pPr><w:pStyle w:val="Heading1"/>'
            '<w:tabs><w:tab w:val="left" w:pos="540"/></w:tabs></w:pPr>'
            f'<w:r><w:t>{roman}.</w:t><w:tab/><w:t xml:space="preserve">{body_label}</w:t></w:r></w:p>'
        )
        xml_header = _apply_style_to_xml(
            xml_snippet=xml_header, title_style=effective, content_style=effective, fallback_style={}
        )
        _append_xml_to_body(doc, xml_header)

    def _extract_sub_sections(self, syllabus: Syllabus | None) -> dict:
        if not syllabus:
            return {}
        try:
            from syllabuses.serializer import SyllabusDetailSerializer
            s_data = SyllabusDetailSerializer(syllabus).data
            return {
                sub.get("code"): sub
                for m in s_data.get("main_sections", [])
                for sub in m.get("sub_sections", [])
                if isinstance(sub, dict) and sub.get("code")
            }
        except Exception:
            logger.exception("Không thể trích xuất sub_sections cho syllabus %s", getattr(syllabus, "id", None))
            return {}

    @staticmethod
    def _create_base_document() -> Document:
        doc = Document()
        section = doc.sections[0]
        section.page_width = Cm(DEFAULT_PAGE_WIDTH_CM)
        section.page_height = Cm(DEFAULT_PAGE_HEIGHT_CM)
        section.top_margin = Cm(DEFAULT_TOP_MARGIN_CM)
        section.bottom_margin = Cm(DEFAULT_BOTTOM_MARGIN_CM)
        section.left_margin = Cm(DEFAULT_LEFT_MARGIN_CM)
        section.right_margin = Cm(DEFAULT_RIGHT_MARGIN_CM)
        section.different_first_page_header_footer = False
        return doc

    @staticmethod
    def _enable_update_fields_on_open(doc: Document) -> None:
        try:
            settings_el = doc.settings.element
        except Exception:
            return
        existing = get_or_add_xml(settings_el, "updateFields")
        existing.set(wtag("val"), "true")
