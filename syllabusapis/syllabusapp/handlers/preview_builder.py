"""Facade PreviewBuilder dựng JSON AST xem trước nội tuyến cho 1 TemplateBlock."""
import copy
from docx import Document

from handlers.docx_renderer.block_processor import BlockProcessor
from handlers.docx_renderer.facade import ShellDocxRenderer
from handlers.preview.ooxml_ast_serializer import OoxmlAstSerializer
from handlers.sample_data import build_sample_context
from syllabuses.models import Syllabus, TemplateBlock


class PreviewBuilder:
    """Build structured JSON preview cho 1 block in-memory, ủy quyền parse XML cho OoxmlAstSerializer."""

    _serialize_body = staticmethod(OoxmlAstSerializer.serialize_body)
    _serialize_paragraph = staticmethod(OoxmlAstSerializer.serialize_paragraph)
    _extract_alignment = staticmethod(OoxmlAstSerializer.extract_alignment)
    _extract_spacing = staticmethod(OoxmlAstSerializer.extract_spacing)
    _serialize_run = staticmethod(OoxmlAstSerializer.serialize_run)
    _extract_font = staticmethod(OoxmlAstSerializer.extract_font)
    _serialize_table = staticmethod(OoxmlAstSerializer.serialize_table)
    _measure_vertical_span = staticmethod(OoxmlAstSerializer.measure_vertical_span)
    _compute_rowspans = staticmethod(OoxmlAstSerializer.compute_rowspans)
    _serialize_cell = staticmethod(OoxmlAstSerializer.serialize_cell)

    @classmethod
    def build(
        cls,
        block: TemplateBlock,
        style_config: dict | None = None,
        syllabus: Syllabus | None = None,
        custom_columns: list[dict] | None = None,
        object_ids: list[str] | None = None,
        sub_position: int | None = None,
        with_context: bool = False,
        block_config: dict | None = None,
    ) -> dict:
        """Render một block trong bộ nhớ và trả về dữ liệu JSON preview."""
        if not block:
            return {
                "block_code": "",
                "block_name": "",
                "block_type": "text",
                "elements": [],
                "context": {"prev": None, "next": None},
            }

        if sub_position is None and block.template_id:
            sub_position = cls._resolve_sub_position(block)

        temp_block = cls._clone_block_with_style(block, style_config, block_config)
        data_context, sub_sections_map = cls._build_data_context(syllabus, block=temp_block)
        block_layout = dict(getattr(temp_block.template, "block_layout", {}) or {})
        if block_config and block_config.get("label_overrides"):
            tbl_code = (temp_block.config or {}).get("table_code") or (temp_block.config or {}).get("code") or temp_block.code.lower()
            overrides = dict(block_layout.get("label_overrides") or {})
            overrides[tbl_code] = block_config.get("label_overrides")
            block_layout["label_overrides"] = overrides

        doc = Document()
        BlockProcessor._render_block(
            doc,
            temp_block,
            data_context,
            block_layout,
            sub_sections_map,
            custom_columns=custom_columns,
            object_ids=object_ids,
            syllabus=syllabus,
            sub_position=sub_position,
        )

        elements = OoxmlAstSerializer.serialize_body(doc._body._element)
        context_data = cls._resolve_context_blocks(block) if with_context else {"prev": None, "next": None}
        return {
            "block_code": temp_block.code,
            "code": (temp_block.config or {}).get("code") or temp_block.code,
            "block_name": temp_block.name,
            "block_type": temp_block.block_type,
            "elements": elements,
            "context": context_data,
        }

    @staticmethod
    def _find_linked_subsection(block: TemplateBlock):
        """Tìm TemplateSubSection tương ứng với block (ưu tiên liên kết 1-1 sub_section_id)."""
        if not block:
            return None
        if getattr(block, "sub_section_id", None):
            return block.sub_section
        if not block.template_id:
            return None
        from syllabuses.models import TemplateSubSection
        code = (block.config or {}).get("code") or block.code
        sub = TemplateSubSection.objects.filter(
            main_section__template_id=block.template_id,
            code=code,
        ).first()
        if sub:
            return sub
        return TemplateSubSection.objects.filter(
            main_section__template_id=block.template_id,
            name=block.name,
        ).first()

    @classmethod
    def _resolve_context_blocks(cls, block: TemplateBlock) -> dict:
        """Lookup prev/next sub-section trong cùng main_section."""
        current_sub = cls._find_linked_subsection(block)
        if not current_sub:
            return {"prev": None, "next": None}

        from syllabuses.models import TemplateSubSection
        ms = current_sub.main_section
        pos = current_sub.position
        prev_sub = TemplateSubSection.objects.filter(main_section=ms, position=pos - 1).first()
        next_sub = TemplateSubSection.objects.filter(main_section=ms, position=pos + 1).first()
        return {
            "prev": {"name": prev_sub.name, "position": prev_sub.position} if prev_sub else None,
            "next": {"name": next_sub.name, "position": next_sub.position} if next_sub else None,
        }

    @classmethod
    def _resolve_sub_position(cls, block: TemplateBlock) -> int | None:
        """Tìm số thứ tự vị trí của sub-section tương ứng với block."""
        if not block:
            return None
        sub = cls._find_linked_subsection(block)
        return sub.position if sub else block.position

    @staticmethod
    def _clone_block_with_style(
        block: TemplateBlock,
        style_config: dict | None,
        block_config: dict | None = None,
    ) -> TemplateBlock:
        """Tạo bản sao nông của block và ghi đè style hoặc config tạm."""
        temp = copy.copy(block)
        if style_config is not None:
            temp.style_config = style_config
        if block_config is not None:
            temp.config = {**(temp.config or {}), **block_config}
        return temp

    @classmethod
    def _build_data_context(
        cls,
        syllabus: Syllabus | None,
        block: TemplateBlock | None = None,
    ) -> tuple[dict, dict]:
        """Xây dựng data_context và sub_sections_map từ syllabus hoặc mẫu."""
        sample_ctx, sample_subs = build_sample_context([block] if block else None)
        if not syllabus:
            return sample_ctx, sample_subs

        data_ctx = {}
        try:
            from handlers.data_mapper import SyllabusDataMapper
            data_ctx = SyllabusDataMapper(syllabus).build()
        except Exception:
            data_ctx = {}
        renderer = ShellDocxRenderer()
        sub_sections_map = renderer._extract_sub_sections(syllabus)
        return {**sample_ctx, **data_ctx}, (sub_sections_map or sample_subs)
