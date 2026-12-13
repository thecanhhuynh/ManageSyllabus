"""Serializers Template Studio, TemplateBlock và CustomColumn."""
from django.db import transaction
from rest_framework import serializers
from syllabuses.models import (
    CustomColumn,
    CustomColumnValue,
    TemplateBlock,
    TemplateMainSection,
    TemplateSubSection,
    TemplateSyllabus,
    TemplateTableSubSection,
)
from syllabuses.strategies import (
    DefaultStrategy,
    SUB_SECTION_STRATEGIES,
)


class TemplateSubSectionSerializer(serializers.ModelSerializer):
    id = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    display_mode = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    place_holder = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    table_schema = serializers.JSONField(required=False, allow_null=True)
    attribute_group_id = serializers.IntegerField(required=False, allow_null=True)

    class Meta:
        model = TemplateSubSection
        fields = ['id', 'name', 'type', 'code', 'position', 'display_mode', 'place_holder', 'table_schema',
                  'attribute_group_id']

    def to_representation(self, instance):
        """Serialize mục con biểu mẫu kèm các trường đặc thù theo loại."""
        ret = {
            'id': instance.id,
            'name': instance.name,
            'type': instance.type,
            'code': instance.code,
            'position': instance.position,
        }

        if hasattr(instance, 'templatetextsubsection'):
            ret['display_mode'] = instance.templatetextsubsection.display_mode
            ret['place_holder'] = instance.templatetextsubsection.place_holder

        elif hasattr(instance, 'templatetablesubsection'):
            ret['table_schema'] = instance.templatetablesubsection.table_schema

        elif hasattr(instance, 'templateselectionsubsection'):
            ret['attribute_group_id'] = instance.templateselectionsubsection.attribute_group_id

        return ret


class TemplateMainSectionSerializer(serializers.ModelSerializer):
    id = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    sub_sections = TemplateSubSectionSerializer(many=True)

    class Meta:
        model = TemplateMainSection
        fields = ['id', 'name','code', 'position', 'sub_sections']


class TemplateSyllabusBasicSerializer(serializers.ModelSerializer):
    status = serializers.ReadOnlyField()
    syllabuses_count = serializers.SerializerMethodField()
    publish_syllabuses_count = serializers.SerializerMethodField()

    class Meta:
        model = TemplateSyllabus
        fields = [
            'id',
            'name',
            'version',
            'is_active',
            'layout_published_at',
            'status',
            'syllabuses_count',
            'publish_syllabuses_count',
        ]

    def get_syllabuses_count(self, obj):
        """Số lượng đề cương hiện đang gắn với mẫu này."""
        annotated = getattr(obj, 'annotated_syllabuses_count', None)
        if annotated is not None:
            return annotated
        return obj.syllabuses.count()

    def get_publish_syllabuses_count(self, obj):
        """Số lượng đề cương sẽ được nhân bản từ mẫu cha khi ban hành."""
        annotated = getattr(obj, 'annotated_publish_syllabuses_count', None)
        if annotated is not None:
            return annotated
        if not obj.parent_id:
            return 0
        from syllabuses.models import Syllabus
        return Syllabus.objects.filter(template_id=obj.parent_id).count()


class TemplateSyllabusSerializer(TemplateSyllabusBasicSerializer):
    main_sections = TemplateMainSectionSerializer(many=True)

    class Meta(TemplateSyllabusBasicSerializer.Meta):
        fields = [
            *TemplateSyllabusBasicSerializer.Meta.fields,
            'main_sections',
        ]

    def _clean_id(self, item_id):
        """Chuyển đổi ID đầu vào sang số nguyên hoặc None nếu không hợp lệ."""
        if isinstance(item_id, str) and not item_id.isdigit():
            return None
        return int(item_id) if item_id else None

    # [Kỹ thuật: Immutable Tuple Snapshot Diffing]
    # Chuẩn hóa cấu trúc dict/list lồng nhau thành tuple bất biến (immutable)
    # để so sánh bằng phép `!=` chính xác và có thứ tự. Nhờ đó update() bỏ qua
    # ghi DB và bắn thông báo thừa khi dữ liệu gửi lên không hề thay đổi.
    def _normalize_sub_snapshot(self, sub_data):
        """Chuẩn hóa dữ liệu mục con thành tuple để so sánh thay đổi."""
        sub_type = sub_data.get('type') or ''
        base = (
            self._clean_id(sub_data.get('id')),
            sub_data.get('name') or '',
            sub_type,
            sub_data.get('code') or '',
            sub_data.get('position'),
        )
        if sub_type == 'text':
            return base + (
                sub_data.get('display_mode') or 'textarea',
                sub_data.get('place_holder') or '',
            )
        if sub_type == 'table':
            return base + (sub_data.get('table_schema') or None,)
        if sub_type == 'selection':
            return base + (sub_data.get('attribute_group_id'),)
        return base

    def _normalize_main_snapshot(self, mains_list):
        """Chuẩn hóa danh sách phần lớn và mục con thành tuple so sánh."""
        normalized = []
        for main_data in mains_list or []:
            subs = [self._normalize_sub_snapshot(s) for s in main_data.get('sub_sections', [])]
            normalized.append((
                self._clean_id(main_data.get('id')),
                main_data.get('name') or '',
                main_data.get('code') or '',
                main_data.get('position'),
                tuple(subs),
            ))
        return tuple(normalized)

    def _has_template_changes(self, instance, validated_data, main_sections_data):
        """Kiểm tra biểu mẫu có thay đổi thuộc tính hoặc cấu trúc mục."""
        for attr, value in validated_data.items():
            if getattr(instance, attr, None) != value:
                return True
        if main_sections_data is None:
            return False
        current_mains = TemplateMainSectionSerializer(
            instance.main_sections.order_by('position', 'id'),
            many=True,
        ).data
        return self._normalize_main_snapshot(current_mains) != self._normalize_main_snapshot(main_sections_data)

    def _upsert_sub_section(self, main_sec, sub_data, existing_subs):
        """Tạo mới hoặc cập nhật mục con biểu mẫu theo strategy tương ứng."""
        sub_id = self._clean_id(sub_data.pop('id', None))
        sub_type = sub_data.get('type')
        strategy = SUB_SECTION_STRATEGIES.get(sub_type, DefaultStrategy())
        return strategy.upsert_template(main_sec, sub_data, existing_subs, sub_id)

    @transaction.atomic
    def create(self, validated_data):
        """Tạo biểu mẫu mới cùng các phần mục và đồng bộ danh sách block."""
        main_sections_data = validated_data.pop('main_sections', [])
        template = TemplateSyllabus.objects.create(**validated_data)

        for main_data in main_sections_data:
            sub_sections_data = main_data.pop('sub_sections', [])
            main_sec = TemplateMainSection.objects.create(template=template, **main_data)
            for sub_data in sub_sections_data:
                self._upsert_sub_section(main_sec, sub_data, {})

        from services.template_block_sync_service import TemplateBlockSyncService
        TemplateBlockSyncService.sync_blocks_for_template(template)
        return template

    @transaction.atomic
    def update(self, instance, validated_data):
        """Cập nhật biểu mẫu, cấu trúc phần mục và đồng bộ lại các block."""
        main_sections_data = validated_data.pop('main_sections', None)
        if not self._has_template_changes(instance, validated_data, main_sections_data):
            return instance

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        if main_sections_data is not None:
            existing_mains = {m.id: m for m in instance.main_sections.all()}
            incoming_main_ids = []

            for main_data in main_sections_data:
                main_id = self._clean_id(main_data.pop('id', None))
                sub_sections_data = main_data.pop('sub_sections', [])

                if main_id and main_id in existing_mains:
                    main_sec = existing_mains[main_id]
                    for attr, value in main_data.items():
                        setattr(main_sec, attr, value)
                    main_sec.save()
                else:
                    main_sec = TemplateMainSection.objects.create(template=instance, **main_data)

                incoming_main_ids.append(main_sec.id)
                existing_subs = {s.id: s for s in main_sec.sub_sections.all()}

                incoming_sub_ids = [self._upsert_sub_section(main_sec, sub, existing_subs).id for sub in
                                    sub_sections_data]
                TemplateSubSection.objects.filter(main_section=main_sec).exclude(id__in=incoming_sub_ids).delete()

            TemplateMainSection.objects.filter(template=instance).exclude(id__in=incoming_main_ids).delete()
            from services.template_block_sync_service import TemplateBlockSyncService
            TemplateBlockSyncService.sync_blocks_for_template(instance)
        instance.save()
        return instance


class TemplateBlockSerializer(serializers.ModelSerializer):
    template = serializers.PrimaryKeyRelatedField(
        queryset=TemplateSyllabus.objects.all(),
        required=False
    )
    table_schema = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = TemplateBlock
        fields = [
            'id', 'template', 'sub_section', 'code', 'name', 'block_type',
            'xml_template', 'style_config', 'reference_class',
            'config', 'position', 'is_active', 'table_schema',
        ]
        read_only_fields = ['id', 'table_schema']

    def get_table_schema(self, obj):
        """Lấy schema bảng tương ứng với block ưu tiên qua liên kết 1-1 sub_section."""
        if obj.block_type != 'table':
            return None
        if obj.sub_section_id and hasattr(obj.sub_section, 'templatetablesubsection'):
            linked_schema = obj.sub_section.templatetablesubsection.table_schema
            if linked_schema:
                return linked_schema
        cfg = obj.config or {}
        code = cfg.get('table_code') or cfg.get('code') or obj.code
        from syllabuses.models import TemplateTableSubSection
        tpl_sub = TemplateTableSubSection.objects.filter(
            main_section__template_id=obj.template_id,
            code=code,
        ).first()
        if tpl_sub and tpl_sub.table_schema:
            return tpl_sub.table_schema
        return cfg.get('table_schema')


class CustomColumnSerializer(serializers.ModelSerializer):
    template = serializers.PrimaryKeyRelatedField(
        queryset=TemplateSyllabus.objects.all(),
        required=False
    )

    class Meta:
        model = CustomColumn
        fields = [
            'id', 'template', 'table_code', 'level', 'column_key',
            'column_label', 'column_type', 'default_value',
            'position', 'is_active',
        ]
        read_only_fields = ['id', 'column_key']

    def validate(self, attrs):
        """Kiểm tra giới hạn tối đa 10 cột tùy biến hoạt động mỗi bảng."""
        template = attrs.get('template') or (self.instance.template if self.instance else None)
        table_code = attrs.get('table_code') or (self.instance.table_code if self.instance else None)
        is_active = attrs.get('is_active', True)

        if not self.instance and is_active and template and table_code:
            active_count = CustomColumn.objects.filter(
                template=template, table_code=table_code, is_active=True
            ).count()
            if active_count >= 10:
                raise serializers.ValidationError("Mỗi bảng chỉ được phép cấu hình tối đa 10 cột tùy biến theo Golden Rule #5.")
        return attrs


class CustomColumnValueSerializer(serializers.ModelSerializer):
    column_key = serializers.CharField(source='column.column_key', read_only=True)
    table_code = serializers.CharField(source='column.table_code', read_only=True)

    class Meta:
        model = CustomColumnValue
        fields = ['id', 'column', 'column_key', 'table_code', 'object_id', 'value']
        read_only_fields = ['id', 'column_key', 'table_code']
