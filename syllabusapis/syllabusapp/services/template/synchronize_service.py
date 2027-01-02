import copy
import json
import time
import uuid
from datetime import datetime, timezone

from services.cache.redis_client import get_redis_client
from services.realtime.sse_metrics import observe_publish_latency, record_event_dropped

from syllabuses.models import (
    AttributeGroup,
    Syllabus, MainSection, SubSection, TextSubSection,
    SelectionSubSection, TableSubSection,
    TemplateMainSection, TemplateSubSection
)

class SubSectionSyncStrategy:
    """Base Strategy xử lý khởi tạo và cập nhật SubSection mặc định"""
    def create(self, main_sec, tpl_sub):
        """Tạo mới tiểu mục SubSection từ cấu hình tiểu mục mẫu."""
        return SubSection.objects.create(
            main_section=main_sec, code=tpl_sub.code, type=tpl_sub.type,
            name=tpl_sub.name, position=tpl_sub.position, requires_update=True
        )

    def update(self, sub_sec, tpl_sub):
        """Cập nhật tên và vị trí của tiểu mục theo tiểu mục mẫu."""
        sub_sec.name = tpl_sub.name
        sub_sec.position = tpl_sub.position
        sub_sec.save()
        return sub_sec

class TextSyncStrategy(SubSectionSyncStrategy):
    def create(self, main_sec, tpl_sub):
        """Tạo mới TextSubSection với display_mode và placeholder từ mẫu."""
        display_mode = (
            (tpl_sub.templatetextsubsection.display_mode or 'textarea')
            if hasattr(tpl_sub, 'templatetextsubsection')
            else 'textarea'
        )
        place_holder = tpl_sub.templatetextsubsection.place_holder if hasattr(tpl_sub, 'templatetextsubsection') else ''
        return TextSubSection.objects.create(
            main_section=main_sec, code=tpl_sub.code, type=tpl_sub.type,
            name=tpl_sub.name, position=tpl_sub.position,
            display_mode=display_mode, place_holder=place_holder, requires_update=True
        )

    def update(self, sub_sec, tpl_sub):
        """Cập nhật TextSubSection đồng bộ display_mode và placeholder."""
        super().update(sub_sec, tpl_sub)
        if not hasattr(sub_sec, 'textsubsection') or not hasattr(tpl_sub, 'templatetextsubsection'):
            return sub_sec
        tpl_text = tpl_sub.templatetextsubsection
        sub_sec.textsubsection.display_mode = tpl_text.display_mode or 'textarea'
        sub_sec.textsubsection.place_holder = tpl_text.place_holder or ''
        sub_sec.textsubsection.save(update_fields=['display_mode', 'place_holder'])
        return sub_sec

class SelectionSyncStrategy(SubSectionSyncStrategy):
    @staticmethod
    def _resolve_valid_group_id(tpl_sub):
        if not hasattr(tpl_sub, 'templateselectionsubsection'):
            return None
        attr_group_id = tpl_sub.templateselectionsubsection.attribute_group_id
        if not attr_group_id:
            return None
        if not AttributeGroup.objects.filter(id=attr_group_id).exists():
            return None
        return attr_group_id

    def create(self, main_sec, tpl_sub):
        """Tạo mới SelectionSubSection gắn nhóm thuộc tính từ tiểu mục mẫu."""
        attr_group_id = self._resolve_valid_group_id(tpl_sub)
        if not attr_group_id:
            return None
        return SelectionSubSection.objects.create(
            main_section=main_sec, code=tpl_sub.code, type=tpl_sub.type,
            name=tpl_sub.name, position=tpl_sub.position, attribute_group_id=attr_group_id, requires_update=True
        )

    def update(self, sub_sec, tpl_sub):
        """Cập nhật SelectionSubSection đồng bộ attribute_group từ mẫu."""
        super().update(sub_sec, tpl_sub)
        if not hasattr(sub_sec, 'selectionsubsection'):
            return sub_sec
        attr_group_id = self._resolve_valid_group_id(tpl_sub)
        if not attr_group_id:
            return sub_sec
        sub_sec.selectionsubsection.attribute_group_id = attr_group_id
        sub_sec.selectionsubsection.save()
        return sub_sec

class TableSyncStrategy(SubSectionSyncStrategy):
    def create(self, main_sec, tpl_sub):
        """Tạo mới TableSubSection với cấu trúc bảng khởi tạo từ mẫu."""
        schema = self._get_template_schema(tpl_sub)
        return TableSubSection.objects.create(
            main_section=main_sec,
            code=tpl_sub.code,
            type=tpl_sub.type,
            name=tpl_sub.name,
            position=tpl_sub.position,
            data=schema,
            requires_update=True,
        )

    def _get_template_schema(self, tpl_sub):
        """Trích xuất và chuẩn hóa JSON schema bảng từ tiểu mục mẫu."""
        raw_schema = None
        if hasattr(tpl_sub, 'table_schema'):
            raw_schema = tpl_sub.table_schema
        elif hasattr(tpl_sub, 'templatetablesubsection'):
            raw_schema = tpl_sub.templatetablesubsection.table_schema

        if not raw_schema:
            return {"columns": [], "rows": []}
        if isinstance(raw_schema, str):
            try:
                raw_schema = json.loads(raw_schema)
            except Exception:
                return {"columns": [], "rows": []}
        schema = copy.deepcopy(raw_schema) if isinstance(raw_schema, dict) else {}
        schema.setdefault("columns", [])
        schema.setdefault("rows", [])
        return schema

SYNC_STRATEGIES = {
    'text': TextSyncStrategy(),
    'selection': SelectionSyncStrategy(),
    'table': TableSyncStrategy(),
}

redis_client = get_redis_client()

class TemplateSyncService:
    @classmethod
    def _sync_main_sections(cls, syllabus, tpl_mains):
        """Đồng bộ danh sách mục chính của đề cương theo template."""
        valid_main_codes = [m.code for m in tpl_mains]
        main_upsert_list = [
            MainSection(
                syllabus=syllabus, code=tpl_main.code,
                name=tpl_main.name, position=tpl_main.position
            ) for tpl_main in tpl_mains
        ]
        MainSection.objects.bulk_create(
            main_upsert_list,
            update_conflicts=True,
            update_fields=['name', 'position']
        )
        MainSection.objects.filter(syllabus=syllabus).exclude(code__in=valid_main_codes).delete()

    @classmethod
    def _sync_sub_sections_for_main(cls, target_main, tpl_main, tpl_subs):
        """Đồng bộ các tiểu mục thuộc một mục chính theo chiến lược loại."""
        subs_in_main = [s for s in tpl_subs if s.main_section_id == tpl_main.id]
        valid_codes = [s.code for s in subs_in_main]

        for tpl_sub in subs_in_main:
            sub_sec = SubSection.objects.filter(main_section=target_main, code=tpl_sub.code).first()
            strategy = SYNC_STRATEGIES.get(tpl_sub.type, SubSectionSyncStrategy())
            if not sub_sec:
                strategy.create(target_main, tpl_sub)
                continue
            strategy.update(sub_sec, tpl_sub)

        SubSection.objects.filter(main_section=target_main).exclude(code__in=valid_codes).delete()

    @classmethod
    def _sync_single_syllabus(cls, syllabus, tpl_mains, tpl_subs):
        """Tăng revision và đồng bộ mục chính, tiểu mục cho một đề cương."""
        syllabus.revision += 1
        syllabus.save(update_fields=['revision'])
        cls._sync_main_sections(syllabus, tpl_mains)

        existing_mains = {m.code: m for m in MainSection.objects.filter(syllabus=syllabus)}
        for tpl_main in tpl_mains:
            target_main = existing_mains.get(tpl_main.code)
            if not target_main:
                continue
            cls._sync_sub_sections_for_main(target_main, tpl_main, tpl_subs)

    @classmethod
    def sync(cls, template_instance):
        """Đồng bộ toàn bộ đề cương dùng template và phát event Redis."""
        print(f"--- Start sync Template ID: {template_instance.id} ---")
        syllabuses = Syllabus.objects.filter(template=template_instance)
        tpl_mains = list(TemplateMainSection.objects.filter(template=template_instance))
        tpl_subs = list(TemplateSubSection.objects.filter(main_section__in=tpl_mains))

        for syllabus in syllabuses:
            cls._sync_single_syllabus(syllabus, tpl_mains, tpl_subs)

        print("--- Sync completed ---")
        from services.cache.syllabus_cache_service import SyllabusCacheService
        SyllabusCacheService.invalidate_template(template_instance.id)
        start_ts = time.perf_counter()
        payload = {
            'event_id': str(uuid.uuid4()),
            'action': 'sync_completed',
            'template_id': template_instance.id,
            'emitted_at': datetime.now(tz=timezone.utc).isoformat(),
        }
        try:
            redis_client.publish('syllabus_sync_channel', json.dumps(payload))
            observe_publish_latency(
                'syllabus_sync_channel', time.perf_counter() - start_ts
            )
        except Exception as err:
            record_event_dropped('redis_publish_error')
            print(f"Redis publish warning (template {template_instance.id}): {err}")