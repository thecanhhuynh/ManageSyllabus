"""Serializers đề cương môn học, mục lớn/tiểu mục và chi tiết đề cương."""
import copy

from .academic_serializers import (
    AttributeValueSerializer,
    CreditSerializer,
    SubjectSerializer,
    TrainingProgramBasicSerializer,
)
from .reference_serializers import (
    AssessmentSerializer,
    COwithCLOSerializer,
    CourseObjectiveSerializer,
    RequirementSubjectSerializer,
    SyllabusLearningMaterialSerializer,
    TeachingSessionSerializer,
)
from .user_serializers import (
    LecturerBasicSerializer,
    LecturerInfoSerializer,
    SyllabusSignatureSerializer,
)
from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from services.syllabus import (
    AssessmentReferenceUpdater,
    CourseLearningOutcomesReferenceUpdater,
    CreditReferenceUpdater,
    LearningMaterialReferenceUpdater,
    ObjectiveOutcomesReferenceUpdater,
    RequirementSubjectReferenceUpdater,
    TeachingScheduleReferenceUpdater,
)
from syllabuses.models import (
    Faculty,
    Lecturer,
    MainSection,
    ReferenceSubSection,
    SelectionSubSection,
    SubSection,
    Subject,
    Syllabus,
    TableSubSection,
    TemplateSyllabus,
    TemplateTableSubSection,
    TextSubSection,
    TrainingProgram,
    TrainingProgramSyllabus,
)
from syllabuses.strategies import (
    DefaultStrategy,
    SUB_SECTION_STRATEGIES,
)


class SyllabusSerializer(serializers.ModelSerializer):
    subject = SubjectSerializer(read_only=True)
    lecturer = LecturerBasicSerializer(read_only=True)
    is_approved = serializers.BooleanField(read_only=True)
    approved_by_name = serializers.SerializerMethodField()
    approved_date = serializers.DateTimeField(format="%d/%m/%Y %H:%M", read_only=True)
    training_programs = TrainingProgramBasicSerializer(many=True, read_only=True)

    subject_obj = serializers.PrimaryKeyRelatedField(
        queryset=Subject.objects.all(), write_only=True, source="subject",
    )
    template_obj = serializers.PrimaryKeyRelatedField(
        queryset=TemplateSyllabus.objects.all(), write_only=True, source="template",
    )
    faculty_obj = serializers.PrimaryKeyRelatedField(
        queryset=Faculty.objects.all(), write_only=True, source="faculty",
    )
    lecturer_obj = serializers.SlugRelatedField(
        queryset=Lecturer.objects.all(),
        slug_field='user_id',
        write_only=True,
        source="lecturer"
    )
    training_program_obj = serializers.PrimaryKeyRelatedField(
        queryset=TrainingProgram.objects.all(), write_only=True,
    )

    class Meta:
        model = Syllabus
        fields = [
            'id', 'name', 'status', 'created_date',
            'is_approved', 'approved_by', 'approved_by_name', 'approved_date',
            'subject', 'lecturer', 'training_programs',
            'subject_obj', 'template_obj', 'faculty_obj', 'lecturer_obj', 'training_program_obj'
        ]

    def get_approved_by_name(self, obj):
        """Trả về họ tên hoặc username người phê duyệt đề cương."""
        if not obj or not obj.approved_by:
            return ""
        name = f"{obj.approved_by.last_name} {obj.approved_by.first_name}".strip()
        return name if name else obj.approved_by.username

    def validate(self, attrs):
        """Kiểm tra môn học chưa có đề cương trùng trong cùng CTĐT."""
        subject = attrs.get('subject')
        tp = attrs.get('training_program_obj')
        if subject and tp and not self.instance:
            if Syllabus.objects.filter(training_programs=tp, subject=subject).exists():
                raise serializers.ValidationError({
                    "err_msg": f"Môn học '{subject.name}' đã có đề cương trong chương trình đào tạo '{tp.name}'."
                })
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        """Tạo đề cương mới từ biểu mẫu và gửi thông báo cho giảng viên."""
        training_program = validated_data.pop('training_program_obj', None)

        syllabus = Syllabus.objects.create(status="Draft", **validated_data)

        TrainingProgramSyllabus.objects.create(
            training_program=training_program,
            syllabus=syllabus
        )

        template_obj = validated_data['template']
        main_sections_qs = template_obj.main_sections.prefetch_related('sub_sections').all()

        for tpl_main in main_sections_qs:
            main_sec = MainSection.objects.create(
                syllabus=syllabus, code=tpl_main.code,
                name=tpl_main.name, position=tpl_main.position
            )

            for tpl_sub in tpl_main.sub_sections.all():
                strategy = SUB_SECTION_STRATEGIES.get(tpl_sub.type, DefaultStrategy())
                strategy.init_syllabus_sub_section(tpl_sub, main_sec)

        from services.realtime.notify_service import NotifyService
        NotifyService.notify_lecturer_syllabus(
            syllabus,
            f'Bạn được phân công biên soạn đề cương "{syllabus.name}".',
        )
        return syllabus


class SyllabusBasicSerializer(serializers.ModelSerializer):
    subject_name = serializers.CharField(source='subject.name', read_only=True)
    subject_code = serializers.CharField(source='subject.code', read_only=True)
    lecturer_id = serializers.IntegerField()
    lecturer_name = serializers.SerializerMethodField()
    is_approved = serializers.BooleanField(read_only=True)
    approved_by_name = serializers.SerializerMethodField()
    approved_date = serializers.DateTimeField(format="%d/%m/%Y %H:%M", read_only=True)
    training_programs = TrainingProgramBasicSerializer(many=True, read_only=True)

    class Meta:
        model = Syllabus
        fields = [
            'id', 'name', 'status', 'is_approved', 'approved_by', 'approved_by_name',
            'approved_date', 'subject_name', 'subject_code', 'lecturer_id', 'lecturer_name', 'created_date',
            'start_date_edition', 'end_date_edition', 'edit_date', 'training_programs'
        ]

    def get_lecturer_name(self, obj):
        """Trả về họ tên giảng viên phụ trách đề cương."""
        if not obj.lecturer or not obj.lecturer.user:
            return "N/A"
        return f"{obj.lecturer.user.last_name} {obj.lecturer.user.first_name}"

    def get_lecturer_id(self, obj):
        """Trả về mã người dùng của giảng viên phụ trách."""
        if not obj.lecturer or not obj.lecturer.user:
            return "N/A"
        return obj.lecturer.user.id

    def get_approved_by_name(self, obj):
        """Trả về họ tên hoặc username người phê duyệt đề cương."""
        if not obj or not obj.approved_by:
            return ""
        name = f"{obj.approved_by.last_name} {obj.approved_by.first_name}".strip()
        return name if name else obj.approved_by.username


class BaseSubSectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubSection
        fields = ['id', 'name', 'position', 'type', 'code', 'requires_update']


class TextSubSectionSerializer(BaseSubSectionSerializer):
    class Meta(BaseSubSectionSerializer.Meta):
        model = TextSubSection
        fields = BaseSubSectionSerializer.Meta.fields + ['content', 'display_mode', 'place_holder']

    def to_representation(self, instance):
        data = super().to_representation(instance)
        from syllabuses.strategies import SUBJECT_LINKED_TEXT_FIELDS, resolve_subject_linked_value
        if instance.code not in SUBJECT_LINKED_TEXT_FIELDS:
            return data
        main_sec = getattr(instance, 'main_section', None)
        syllabus = getattr(main_sec, 'syllabus', None)
        data['content'] = resolve_subject_linked_value(instance.code, syllabus)
        data['display_mode'] = 'readonly'
        return data


class SelectionSubSectionSerializer(BaseSubSectionSerializer):
    selected_values = AttributeValueSerializer(many=True, read_only=True)
    attribute_group_id = serializers.IntegerField(source='attribute_group.id', read_only=True)
    class Meta(BaseSubSectionSerializer.Meta):
        model = SelectionSubSection
        fields = BaseSubSectionSerializer.Meta.fields + ['attribute_group_id','selected_values']


class ReferenceSubSectionSerializer(BaseSubSectionSerializer):
    reference_data = serializers.SerializerMethodField()

    class Meta(BaseSubSectionSerializer.Meta):
        model = ReferenceSubSection
        fields = BaseSubSectionSerializer.Meta.fields + ['reference_data']

    def get_reference_data(self, obj):
        """Lấy dữ liệu tham chiếu đã serialize theo mã của mục con."""
        syllabus = obj.main_section.syllabus
        code = obj.code

        strategy_map = {
            'credit': (CreditSerializer, getattr(syllabus.subject, 'credit', None), False),
            'lecturer_info': (LecturerInfoSerializer, getattr(syllabus, 'lecturer', None), False),
            'requirement_subject': (
                RequirementSubjectSerializer,
                syllabus.subject.required_by_relation.select_related('require_subject', 'type_requirement').all(),
                True,
            ),
            'objective_outcomes': (
                CourseObjectiveSerializer,
                syllabus.course_objectives.prefetch_related('programme_learning_outcomes').all(),
                True,
            ),
            'course_learning_outcomes': (
                COwithCLOSerializer,
                syllabus.course_objectives.prefetch_related(
                    'course_learning_outcomes__plo_association'
                ).all(),
                True,
            ),
            'learning_material': (
                SyllabusLearningMaterialSerializer,
                syllabus.syllabuslearningmaterial_set.select_related(
                    'learning_material', 'type_material'
                ).all(),
                True,
            ),
            'assessment_method': (
                AssessmentSerializer,
                syllabus.assessments.select_related('type_assessment').prefetch_related(
                    'assessment_methods__course_learning_outcomes__plo_association'
                ).all(),
                True,
            ),
            'teaching_sessions': (
                TeachingSessionSerializer,
                syllabus.teaching_sessions.select_related('schedule_group').prefetch_related(
                    'activities',
                    'course_learning_outcomes__plo_association',
                    'assessments__type_assessment',
                    'learning_materials',
                ).all(),
                True,
            ),
            'teaching_schedule': (
                TeachingSessionSerializer,
                syllabus.teaching_sessions.select_related('schedule_group').prefetch_related(
                    'activities',
                    'course_learning_outcomes__plo_association',
                    'assessments__type_assessment',
                    'learning_materials',
                ).all(),
                True,
            ),
        }

        strategy = strategy_map.get(code)
        if strategy:
            serializer_class, data_source, is_many = strategy
            if data_source is not None:
                return serializer_class(data_source, many=is_many, context=self.context).data

        return None


class TableSubSectionSerializer(serializers.ModelSerializer):
    table_schema = serializers.SerializerMethodField()

    class Meta(BaseSubSectionSerializer.Meta):
        model = TableSubSection
        fields = BaseSubSectionSerializer.Meta.fields + ['table_schema']

    def get_table_schema(self, obj):
        """Trả về schema bảng của đề cương hoặc fallback từ biểu mẫu."""
        data = copy.deepcopy(obj.data) if isinstance(obj.data, dict) else {}
        if data.get('rows'):
            return data
        return self._fallback_template_schema(obj, data)

    def _fallback_template_schema(self, obj, data):
        """Bổ sung cột, dòng và tiêu đề cột đầu từ bảng biểu mẫu gốc."""
        template = getattr(getattr(obj.main_section, 'syllabus', None), 'template', None)
        if not template:
            return data
        from syllabuses.models import TemplateTableSubSection
        tpl_sub = TemplateTableSubSection.objects.filter(
            main_section__template=template, code=obj.code
        ).first()
        if not tpl_sub or not tpl_sub.table_schema:
            return data
        tpl_schema = tpl_sub.table_schema
        if not data.get('columns') and tpl_schema.get('columns'):
            data['columns'] = tpl_schema['columns']
        if not data.get('rows') and tpl_schema.get('rows'):
            data['rows'] = tpl_schema['rows']
        if 'firstColumnHeader' not in data and 'firstColumnHeader' in tpl_schema:
            data['firstColumnHeader'] = tpl_schema['firstColumnHeader']
        return data


class SubSectionSerializer(BaseSubSectionSerializer):
    class Meta:
        model = SubSection
        fields = ['id', 'name', 'position', 'type', 'code', 'requires_update']

    def to_representation(self, instance):
        """Chọn serializer con phù hợp theo loại của mục con."""
        strategy_map = {
            'text': (TextSubSectionSerializer, 'textsubsection'),
            'selection': (SelectionSubSectionSerializer, 'selectionsubsection'),
            'reference': (ReferenceSubSectionSerializer, 'referencesubsection'),
            'table': (TableSubSectionSerializer, 'tablesubsection'),
        }

        strategy = strategy_map.get(instance.type)
        if strategy:
            serializer_class, child_relation_name = strategy
            try:
                child_instance = getattr(instance, child_relation_name)

                return serializer_class(child_instance).data
            except AttributeError as e:
                pass

        return super().to_representation(instance)


class SectionSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    sub_sections = SubSectionSerializer(many=True, required=False)

    class Meta:
        model = MainSection
        fields = ['id', 'name', 'code', 'position', 'sub_sections']


class SyllabusDetailSerializer(serializers.ModelSerializer):
    subject = SubjectSerializer(read_only=True)
    main_sections = SectionSerializer(many=True, required=False)
    label_overrides = serializers.SerializerMethodField()
    teaching_activity_types = serializers.SerializerMethodField()
    signatures = SyllabusSignatureSerializer(many=True, read_only=True)
    is_approved = serializers.BooleanField(read_only=True)
    approved_by_name = serializers.SerializerMethodField()
    approved_date = serializers.DateTimeField(format="%d/%m/%Y %H:%M", read_only=True)
    faculty_name = serializers.CharField(source='faculty.name', read_only=True, default="N/A")
    lecturer_name = serializers.SerializerMethodField()
    lecturer_id = serializers.IntegerField(read_only=True)
    training_programs = TrainingProgramBasicSerializer(many=True, read_only=True)

    class Meta:
        model = Syllabus
        fields = [
            'id', 'name', 'template', 'subject', 'status', 'is_approved', 'approved_by',
            'approved_by_name', 'approved_date', 'faculty_name', 'lecturer_name', 'lecturer_id',
            'signatures', 'main_sections', 'start_date_edition', 'end_date_edition',
            'revision', 'label_overrides', 'teaching_activity_types', 'training_programs'
        ]

    def get_lecturer_name(self, obj):
        """Trả về họ tên đầy đủ của giảng viên biên soạn."""
        if not obj.lecturer or not obj.lecturer.user:
            return "N/A"
        return f"{obj.lecturer.user.last_name} {obj.lecturer.user.first_name}"

    def get_approved_by_name(self, obj):
        """Trả về họ tên hoặc username người phê duyệt đề cương."""
        if not obj or not obj.approved_by:
            return ""
        name = f"{obj.approved_by.last_name} {obj.approved_by.first_name}".strip()
        return name if name else obj.approved_by.username

    def get_label_overrides(self, obj):
        """Lấy cấu hình nhãn tùy chỉnh từ block_layout của biểu mẫu."""
        if not obj or not getattr(obj, 'template', None):
            return {}
        block_layout = getattr(obj.template, 'block_layout', None)
        if not isinstance(block_layout, dict):
            return {}
        return block_layout.get('label_overrides', {})

    def get_teaching_activity_types(self, obj):
        """Lấy danh sách loại hoạt động giảng dạy từ biểu mẫu."""
        template = getattr(obj, 'template', None)
        from handlers.activity_utils import resolve_template_schedule_activities
        return resolve_template_schedule_activities(template=template)

    def update(self, instance, validated_data):
        """Cập nhật đề cương, kiểm tra revision và đồng bộ các mục con."""
        client_revision = self.initial_data.get('revision')

        if client_revision is not None and int(client_revision) != instance.revision:
            raise ValidationError(
                {"err_msg": "Cấu trúc đã thay đổi, vui lòng sao chép dữ liệu và tải lại."})

        validated_data.pop('main_sections', None)
        instance = super().update(instance, validated_data)

        main_sections_data = self.initial_data.get('main_sections', [])

        for main_data in main_sections_data:
            main_id = main_data.get('id')
            if not main_id: continue

            main_instance = MainSection.objects.filter(id=main_id, syllabus=instance).first()
            if not main_instance: continue

            for sub_data in main_data.get('sub_sections', []):
                sub_id = sub_data.get('id')
                if not sub_id: continue

                sub_instance = SubSection.objects.filter(id=sub_id, main_section=main_instance).first()
                if not sub_instance: continue

                strategy = SUB_SECTION_STRATEGIES.get(sub_instance.type, DefaultStrategy())
                strategy.update_syllabus(
                    sub_instance=sub_instance,
                    sub_data=sub_data,
                    syllabus_instance=instance,
                    serializer_instance=self
                )
        instance.revision = instance.revision + 1
        instance.save(update_fields=['revision'])
        return instance

    def _update_credit(self, instance, ref_data):
        """Ủy quyền cập nhật tín chỉ cho CreditReferenceUpdater."""
        CreditReferenceUpdater().update(instance, ref_data)

    def _update_requirement_subjects(self, instance, ref_data):
        """Ủy quyền cập nhật môn điều kiện cho RequirementSubjectReferenceUpdater."""
        RequirementSubjectReferenceUpdater().update(instance, ref_data)

    def _update_objective_outcomes(self, instance, ref_data):
        """Ủy quyền cập nhật mục tiêu môn học cho ObjectiveOutcomesReferenceUpdater."""
        ObjectiveOutcomesReferenceUpdater().update(instance, ref_data)

    def _update_course_learning_outcomes(self, instance, ref_data):
        """Ủy quyền cập nhật CLO-PLO cho CourseLearningOutcomesReferenceUpdater."""
        CourseLearningOutcomesReferenceUpdater().update(instance, ref_data)

    def _update_learning_material(self, instance, ref_data):
        """Ủy quyền cập nhật học liệu cho LearningMaterialReferenceUpdater."""
        LearningMaterialReferenceUpdater().update(instance, ref_data)

    def _update_assessment(self, instance, ref_data):
        """Ủy quyền cập nhật phương pháp đánh giá cho AssessmentReferenceUpdater."""
        AssessmentReferenceUpdater().update(instance, ref_data)

    def _update_teaching_schedule(self, instance, ref_data):
        """Ủy quyền cập nhật kế hoạch giảng dạy cho TeachingScheduleReferenceUpdater."""
        TeachingScheduleReferenceUpdater().update(instance, ref_data)

    _find_duplicate_sessions_in_group = staticmethod(TeachingScheduleReferenceUpdater.find_duplicate_sessions_in_group)
    _validate_schedule_groups = staticmethod(TeachingScheduleReferenceUpdater.validate_schedule_groups)
    _validate_session_content_not_blank = staticmethod(TeachingScheduleReferenceUpdater.validate_session_content_not_blank)
    _save_session_activities = staticmethod(TeachingScheduleReferenceUpdater.save_session_activities)
