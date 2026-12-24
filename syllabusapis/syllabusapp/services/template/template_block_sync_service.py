"""services/template_block_sync_service.py

Service đồng bộ hóa giữa TemplateSubSection và TemplateBlock.
Đảm bảo mọi tiểu mục (mặc định hoặc tự custom) luôn có TemplateBlock tương ứng.
Tuân thủ Clean Code: SRP, Guard Clauses, hàm <= 30 dòng, Soft Delete.
"""

from xml.sax.saxutils import escape
from django.db import transaction
from syllabuses.models import TemplateBlock, TemplateSubSection, TemplateSyllabus

REFERENCE_CLASS_MAP = {
    "credit": "CreditSubRenderer",
    "lecturer_info": "LecturerSubRenderer",
    "requirement_subject": "RequirementSubRenderer",
    "objective_outcomes": "ObjectiveSubRenderer",
    "objectives_and_outcomes": "ObjectiveSubRenderer",
    "course_learning_outcomes": "CLOSubRenderer",
    "clo_plo_matrix": "CLOPLOMatrixSubRenderer",
    "learning_material": "MaterialSubRenderer",
    "assessment_method": "AssessmentSubRenderer",
    "teaching_sessions": "ScheduleSubRenderer",
    "teaching_schedule": "ScheduleSubRenderer",
}


class TemplateBlockSyncService:
    """Đồng bộ hóa tự động từ TemplateSubSection sang TemplateBlock."""

    @classmethod
    def sync_blocks_for_template(cls, template: TemplateSyllabus) -> list[TemplateBlock]:
        """Đồng bộ toàn bộ TemplateBlock cho template từ các tiểu mục."""
        if not template or not getattr(template, "id", None):
            return []

        sub_sections = list(
            TemplateSubSection.objects.filter(
                main_section__template=template
            ).select_related(
                "templatetablesubsection",
                "templateselectionsubsection",
            ).order_by("main_section__position", "position", "id")
        )

        with transaction.atomic():
            existing_blocks = list(TemplateBlock.objects.filter(template=template))
            block_map = cls._index_existing_blocks(existing_blocks)
            active_block_ids = []

            for idx, sub in enumerate(sub_sections, start=1):
                block = cls._sync_single_subsection(template, sub, idx, block_map)
                active_block_ids.append(block.id)

            cls._soft_delete_orphans(existing_blocks, active_block_ids)

        return list(
            TemplateBlock.objects.filter(template=template, is_active=True)
            .select_related("sub_section__templatetablesubsection")
            .order_by("position")
        )

    @staticmethod
    def _index_existing_blocks(existing_blocks: list[TemplateBlock]) -> dict[str, TemplateBlock]:
        """Lập chỉ mục các TemplateBlock hiện có theo sub_section_id, mã và tên block."""
        indexed = {}
        for b in existing_blocks:
            if b.sub_section_id:
                indexed[f"sub_id:{b.sub_section_id}"] = b
            cfg_code = (b.config or {}).get("code")
            if cfg_code:
                indexed[cfg_code] = b
            if b.code:
                indexed[b.code] = b
            if b.name:
                indexed[b.name] = b
        return indexed

    @classmethod
    def _sync_single_subsection(
        cls,
        template: TemplateSyllabus,
        sub: TemplateSubSection,
        position: int,
        block_map: dict[str, TemplateBlock],
    ) -> TemplateBlock:
        """Cập nhật hoặc tạo mới TemplateBlock tương ứng với một tiểu mục."""
        block = (
            block_map.get(f"sub_id:{sub.id}")
            or block_map.get(sub.code)
            or block_map.get(sub.name)
        )
        if block:
            return cls._update_existing_block(block, sub, position)

        return cls._create_new_block(template, sub, position)

    @staticmethod
    def _build_config(sub: TemplateSubSection) -> dict:
        """Tạo dict cấu hình block gồm code, table_schema và attribute_group."""
        cfg = {"code": sub.code, "table_code": sub.code}
        if hasattr(sub, "templatetablesubsection") and sub.templatetablesubsection.table_schema:
            cfg["table_schema"] = sub.templatetablesubsection.table_schema
        if hasattr(sub, "templateselectionsubsection") and sub.templateselectionsubsection.attribute_group_id:
            cfg["attribute_group_id"] = sub.templateselectionsubsection.attribute_group_id
        return cfg

    @classmethod
    def _update_existing_block(
        cls, block: TemplateBlock, sub: TemplateSubSection, position: int
    ) -> TemplateBlock:
        """Cập nhật tên, vị trí, trạng thái hoạt động và config của block."""
        cfg = block.config or {}
        new_cfg = cls._build_config(sub)
        cfg_updated = False
        for k, v in new_cfg.items():
            if cfg.get(k) != v:
                cfg[k] = v
                cfg_updated = True

        name_changed = block.name != sub.name
        block.name = sub.name
        block.position = position
        block.is_active = True
        update_fields = ["name", "position", "is_active"]
        if name_changed and block.block_type in ("text", "selection") and block.xml_template:
            from handlers.docx_renderer.xml_helpers import _override_xml_title_label
            block.xml_template = _override_xml_title_label(block.xml_template, sub.name)
            update_fields.append("xml_template")
        if block.sub_section_id != sub.id:
            block.sub_section = sub
            update_fields.append("sub_section")
        if cfg_updated:
            block.config = cfg
            update_fields.append("config")

        block.save(update_fields=update_fields)
        return block

    @classmethod
    def _create_new_block(
        cls, template: TemplateSyllabus, sub: TemplateSubSection, position: int
    ) -> TemplateBlock:
        """Tạo mới bản ghi TemplateBlock với XML mặc định cho tiểu mục."""
        block_type = cls._resolve_block_type(sub.type)
        ref_class = REFERENCE_CLASS_MAP.get(sub.code) if block_type == "reference" else None
        xml_tpl = cls._build_default_xml(block_type, sub.code, sub.name)
        code = sub.code if sub.code else f"BLOCK_{template.id}_{position:03d}"
        config = cls._build_config(sub)

        return TemplateBlock.objects.create(
            template=template,
            sub_section=sub,
            code=code,
            name=sub.name,
            block_type=block_type,
            xml_template=xml_tpl,
            style_config={},
            reference_class=ref_class,
            config=config,
            position=position,
            is_active=True,
        )

    @staticmethod
    def _resolve_block_type(sub_type: str | None) -> str:
        """Chuẩn hóa loại tiểu mục sang block_type hợp lệ, mặc định text."""
        valid_types = {"text", "selection", "table", "reference"}
        normalized = (sub_type or "").strip().lower()
        if normalized in valid_types:
            return normalized
        return "text"

    @staticmethod
    def _build_default_xml(sub_type: str, code: str, name: str) -> str:
        """Sinh đoạn XML Word mặc định cho block theo loại và mã tiểu mục."""
        safe_name = escape(name or code or "")
        safe_code = code or "field"
        if sub_type == "reference":
            return f'<w:p><w:r><w:t>{{{{REF:{safe_code}}}}}</w:t></w:r></w:p>'
        if sub_type == "table":
            return f'<w:p><w:r><w:t>{{{{TABLE:{safe_code}}}}}</w:t></w:r></w:p>'
        return (
            f'<w:p><w:r><w:rPr><w:b/></w:rPr><w:t>{safe_name}: </w:t></w:r>'
            f'<w:r><w:t>{{{{{safe_code}}}}}</w:t></w:r></w:p>'
        )

    @staticmethod
    def _soft_delete_orphans(
        existing_blocks: list[TemplateBlock], active_block_ids: list[int]
    ) -> None:
        """Vô hiệu hóa các block không còn tiểu mục tương ứng trong mẫu."""
        active_ids_set = set(active_block_ids)
        for b in existing_blocks:
            if b.id in active_ids_set or not b.is_active:
                continue
            b.is_active = False
            b.save(update_fields=["is_active"])
