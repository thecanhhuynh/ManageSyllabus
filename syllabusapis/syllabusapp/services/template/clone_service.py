"""Service nhân bản TemplateSyllabus gồm file DOCX, sections, custom columns và blocks."""
import copy
import os
from django.core.files.base import ContentFile
from django.db import transaction

from services.template.template_block_sync_service import TemplateBlockSyncService
from syllabuses.models import CustomColumn, TemplateBlock, TemplateMainSection, TemplateSyllabus
from syllabuses.strategies import DefaultStrategy, SUB_SECTION_STRATEGIES


class TemplateCloneService:
    """Điều phối nhân bản toàn bộ cấu trúc, file và định dạng của một biểu mẫu."""

    @classmethod
    @transaction.atomic
    def clone(cls, old_template: TemplateSyllabus, new_name: str, new_version: str) -> TemplateSyllabus:
        """Nhân bản biểu mẫu cũ sang phiên bản mới trong một transaction nguyên tử."""
        if TemplateSyllabus.objects.filter(name=new_name, version=new_version).exists():
            raise ValueError("Đề cương mẫu với tên và phiên bản này đã tồn tại.")

        new_template = TemplateSyllabus.objects.create(
            name=new_name,
            version=new_version,
            is_active=False,
            parent_id=old_template.id,
            block_layout=copy.deepcopy(old_template.block_layout or {}),
        )
        cls._clone_template_files(old_template, new_template)
        new_template.save()

        cls._clone_sections(old_template, new_template)
        cls._clone_custom_columns(old_template, new_template)
        cls._clone_template_blocks(old_template, new_template)
        return new_template

    @staticmethod
    def _copy_single_file(src_field, dst_field) -> None:
        """Sao chép nội dung một FileField sang FileField đích an toàn."""
        if not (src_field and src_field.name):
            return
        try:
            src_field.open("rb")
            content = src_field.read()
            filename = os.path.basename(src_field.name)
            dst_field.save(filename, ContentFile(content), save=False)
        except Exception:
            pass
        finally:
            try:
                src_field.close()
            except Exception:
                pass

    @classmethod
    def _clone_template_files(cls, old_template: TemplateSyllabus, new_template: TemplateSyllabus) -> None:
        """Sao chép file DOCX gốc và file sạch từ biểu mẫu cũ sang biểu mẫu mới."""
        cls._copy_single_file(old_template.file, new_template.file)
        cls._copy_single_file(old_template.file_clean, new_template.file_clean)

    @staticmethod
    def _clone_custom_columns(old_template: TemplateSyllabus, new_template: TemplateSyllabus) -> None:
        """Nhân bản các cột tùy biến đang hoạt động sang biểu mẫu mới."""
        for col in old_template.custom_columns.filter(is_active=True):
            CustomColumn.objects.create(
                template=new_template,
                table_code=col.table_code,
                level=col.level,
                column_key=col.column_key,
                column_label=col.column_label,
                column_type=col.column_type,
                default_value=col.default_value,
                position=col.position,
                is_active=True,
            )

    @staticmethod
    def _merge_cloned_block_config(old_cfg: dict | None, new_cfg: dict | None) -> dict:
        """Gộp cấu hình block cũ với các khóa mặc định mới chưa có."""
        merged = copy.deepcopy(old_cfg or {})
        for key, val in (new_cfg or {}).items():
            if key not in merged:
                merged[key] = val
        return merged

    @classmethod
    def _clone_template_blocks(cls, old_template: TemplateSyllabus, new_template: TemplateSyllabus) -> None:
        """Đồng bộ và sao chép cấu hình các block từ biểu mẫu cũ sang mới."""
        TemplateBlockSyncService.sync_blocks_for_template(new_template)
        old_blocks = list(old_template.blocks.all())
        old_by_code = {b.code: b for b in old_blocks}
        matched_old_ids = set()

        for new_b in new_template.blocks.all():
            old_b = old_by_code.get(new_b.code)
            if not old_b:
                continue
            matched_old_ids.add(old_b.id)
            new_b.config = cls._merge_cloned_block_config(old_b.config, new_b.config)
            new_b.xml_template = old_b.xml_template
            new_b.style_config = copy.deepcopy(old_b.style_config or {})
            new_b.reference_class = old_b.reference_class
            new_b.position = old_b.position
            new_b.is_active = old_b.is_active
            new_b.save()

        for old_b in old_blocks:
            if old_b.id in matched_old_ids or not old_b.is_active:
                continue
            TemplateBlock.objects.create(
                template=new_template,
                code=old_b.code,
                name=old_b.name,
                block_type=old_b.block_type,
                xml_template=old_b.xml_template,
                style_config=copy.deepcopy(old_b.style_config or {}),
                config=copy.deepcopy(old_b.config or {}),
                reference_class=old_b.reference_class,
                position=old_b.position,
                is_active=old_b.is_active,
            )

    @staticmethod
    def _clone_sections(old_template: TemplateSyllabus, new_template: TemplateSyllabus) -> None:
        """Nhân bản toàn bộ phần lớn và mục con sang biểu mẫu mới."""
        for old_main in old_template.main_sections.all():
            new_main = TemplateMainSection.objects.create(
                name=old_main.name,
                template=new_template,
                code=old_main.code,
                position=old_main.position,
            )
            for old_sub in old_main.sub_sections.all():
                strategy = SUB_SECTION_STRATEGIES.get(old_sub.type, DefaultStrategy())
                strategy.clone(old_sub, new_main)
