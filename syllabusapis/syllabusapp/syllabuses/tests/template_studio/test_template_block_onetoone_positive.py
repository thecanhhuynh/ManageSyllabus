"""Unit tests cho liên kết 1-1 giữa TemplateBlock và TemplateSubSection."""
from django.test import TestCase

from handlers.preview_builder import PreviewBuilder
from services.template.template_block_sync_service import TemplateBlockSyncService
from syllabuses.models import (
    TemplateBlock,
    TemplateMainSection,
    TemplateSubSection,
    TemplateSyllabus,
)
from syllabuses.serializer import TemplateBlockSerializer


class TemplateBlockOneToOneLinkTestCase(TestCase):
    """Kiểm thử quan hệ OneToOne giữa TemplateBlock và TemplateSubSection."""

    def setUp(self):
        self.template = TemplateSyllabus.objects.create(
            name="Template 1-1 Test",
            version="v1.0",
        )
        self.main_section = TemplateMainSection.objects.create(
            template=self.template,
            code="MS_1",
            name="Thông tin chung",
            position=1,
        )
        self.sub = TemplateSubSection.objects.create(
            main_section=self.main_section,
            code="CUSTOM_TEXT_001",
            name="Ghi chú ban đầu",
            type="text",
            position=3,
        )

    def test_sync_links_block_onetoone_and_exposes_in_serializer(self):
        blocks = TemplateBlockSyncService.sync_blocks_for_template(self.template)
        self.assertEqual(len(blocks), 1)
        block = blocks[0]
        self.assertEqual(block.sub_section_id, self.sub.id)
        self.assertEqual(self.sub.block.id, block.id)

        serialized = TemplateBlockSerializer(block).data
        self.assertEqual(serialized["sub_section"], self.sub.id)
        self.assertEqual(PreviewBuilder._resolve_sub_position(block), 3)

    def test_rename_subsection_keeps_same_block_and_style_via_onetoone(self):
        block = TemplateBlockSyncService.sync_blocks_for_template(self.template)[0]
        block.style_config = {"title_style": {"bold": True, "font_size_pt": 13}}
        block.save(update_fields=["style_config"])

        self.sub.name = "Ghi chú đã đổi tên"
        self.sub.save(update_fields=["name"])

        blocks = TemplateBlockSyncService.sync_blocks_for_template(self.template)
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0].id, block.id)
        self.assertEqual(blocks[0].name, "Ghi chú đã đổi tên")
        self.assertEqual(blocks[0].style_config["title_style"]["font_size_pt"], 13)

    def test_deleting_subsection_sets_null_and_soft_deletes_block(self):
        block = TemplateBlockSyncService.sync_blocks_for_template(self.template)[0]
        self.sub.delete()

        block.refresh_from_db()
        self.assertIsNone(block.sub_section_id)

        active_blocks = TemplateBlockSyncService.sync_blocks_for_template(self.template)
        self.assertEqual(len(active_blocks), 0)
        block.refresh_from_db()
        self.assertFalse(block.is_active)
