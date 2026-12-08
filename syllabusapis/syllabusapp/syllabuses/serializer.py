import copy

from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from syllabuses.models import User, Lecturer, Faculty, Syllabus, Subject, SubSection, MainSection, TextSubSection, \
    SelectionSubSection, AttributeGroup, AttributeValue, ReferenceSubSection, Credit, RequirementSubject, \
    ProgrammeLearningOutcome, CourseObjective, CourseLearningOutcome, LearningMaterial, TypeRequirement, \
    TypeLearningMaterial, SyllabusLearningMaterial, CloPloAssociation, TypeAssessment, Assessment, Method, \
    ScheduleGroup, TeachingSession, TeachingSessionActivity, Major, TrainingProgram, TemplateSubSection, TemplateSyllabus, TemplateMainSection, \
    TableSubSection, TemplateTableSubSection, \
    TrainingProgramSyllabus, TemplateBlock, CustomColumn, CustomColumnValue, SyllabusSignature, Notification
from services.syllabus import (
    AssessmentReferenceUpdater,
    CourseLearningOutcomesReferenceUpdater,
    CreditReferenceUpdater,
    LearningMaterialReferenceUpdater,
    ObjectiveOutcomesReferenceUpdater,
    RequirementSubjectReferenceUpdater,
    TeachingScheduleReferenceUpdater,
)
from syllabuses.strategies import SUB_SECTION_STRATEGIES, DefaultStrategy

class FacultySerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)

    class Meta:
        model = Faculty
        fields = ['id', 'name']
        extra_kwargs = {
            'name': {'validators': []}
        }

    def validate_name(self, value):
        """Kiểm tra tên khoa không trống và không bị trùng."""
        cleaned = (value or '').strip()
        if not cleaned:
            raise serializers.ValidationError("Tên khoa không được để trống.")
        if self.parent is not None:
            return cleaned
        qs = Faculty.objects.filter(name__iexact=cleaned)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(f'Khoa "{cleaned}" đã tồn tại.')
        return cleaned

class LecturerSerializer(serializers.ModelSerializer):
    faculty = FacultySerializer()
    signature_image = serializers.SerializerMethodField()

    class Meta:
        model = Lecturer
        fields = ['id', 'room', 'faculty', 'faculty_role', 'signature_image', 'is_leader']

    def get_signature_image(self, obj):
        """Trả về URL đầy đủ ảnh chữ ký của giảng viên."""
        if not obj or not obj.signature_image:
            return None
        request = self.context.get('request')
        if request:
            try:
                return request.build_absolute_uri(obj.signature_image.url)
            except Exception:
                pass
        return obj.signature_image.url

class LecturerBasicSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source='user.id', read_only=True)
    first_name = serializers.CharField(source='user.first_name')
    last_name = serializers.CharField(source='user.last_name')
    faculty_name = serializers.CharField(source='faculty.name', read_only=True, default="Chưa có khoa")
    has_signature = serializers.SerializerMethodField()

    class Meta:
        model = Lecturer
        fields = ['id', 'first_name', 'last_name', 'room', 'faculty_name', 'has_signature']

    def get_has_signature(self, obj):
        """Kiểm tra giảng viên đã có ảnh chữ ký hay chưa."""
        return bool(getattr(obj, 'signature_image', None))

class SyllabusSignatureSerializer(serializers.ModelSerializer):
    signature_image = serializers.SerializerMethodField()

    class Meta:
        model = SyllabusSignature
        fields = [
            'id', 'syllabus', 'signer', 'signer_name', 'signer_title', 'role',
            'signature_image', 'status', 'signed_at', 'comments'
        ]

    def get_signature_image(self, obj):
        """Trả về URL đầy đủ ảnh chữ ký trên đề cương."""
        if not obj or not obj.signature_image:
            return None
        request = self.context.get('request')
        if request:
            try:
                return request.build_absolute_uri(obj.signature_image.url)
            except Exception:
                pass
        return obj.signature_image.url

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'first_name', 'last_name', 'username', 'password', 'avatar', 'email', 'user_role', 'is_active']
        extra_kwargs = {
            'password': {
                'write_only': True,
            }
        }

    def validate_password(self, value):
        """Xác thực độ mạnh mật khẩu theo quy tắc Django."""
        from django.contrib.auth.password_validation import validate_password
        validate_password(value)
        return value

    def validate_username(self, value):
        """Kiểm tra định dạng tên đăng nhập hợp lệ."""
        import re
        if not re.match(r'^[a-zA-Z0-9_]{3,30}$', value):
            raise serializers.ValidationError("Tên đăng nhập chỉ được chứa chữ cái, chữ số và dấu gạch dưới (3-30 ký tự).")
        return value

    def validate_email(self, value):
        """Chuẩn hóa và kiểm tra email không bị trùng lặp."""
        if not value:
            return value
        clean_email = value.strip().lower()
        query = User.objects.filter(email__iexact=clean_email)
        if self.instance:
            query = query.exclude(id=self.instance.id)
        if query.exists():
            raise serializers.ValidationError("Địa chỉ email này đã được sử dụng bởi một tài khoản khác.")
        return clean_email

    def to_representation(self, instance):
        """Chuyển đổi dữ liệu người dùng và bổ sung URL ảnh đại diện."""
        data = super().to_representation(instance)
        if instance.avatar:
            data['avatar'] = instance.avatar.url
        return data

    def create(self, validated_data):
        """Tạo tài khoản người dùng mới kèm hồ sơ giảng viên mặc định."""
        with transaction.atomic():
            user = User(**validated_data)
            user.set_password(validated_data['password'])
            user.user_role = User.UserRole.USER
            user.save()

            Lecturer.objects.create(user=user)
            return user

class UserDetailSerializer(UserSerializer):
    lecturer = LecturerSerializer(source='lecturer_profile', read_only=True)

    room = serializers.CharField(
        write_only=True, required=False, allow_blank=True, allow_null=True
    )
    faculty = serializers.PrimaryKeyRelatedField(
        queryset=Faculty.objects.all(),
        write_only=True,
        required=False,
        allow_null=True
    )
    faculty_role = serializers.ChoiceField(
        choices=Lecturer.FacultyRole.choices,
        write_only=True,
        required=False,
        allow_null=True
    )

    class Meta(UserSerializer.Meta):
        fields = [f for f in UserSerializer.Meta.fields if f != 'password'] + [
            'lecturer', 'room', 'faculty', 'faculty_role', 'date_joined', 'last_login'
        ]
        read_only_fields = ['date_joined', 'last_login']

    def validate(self, attrs):
        """Kiểm tra quyền đổi vai trò và ràng buộc khoa cho lãnh đạo."""
        request = self.context.get('request')
        user_role = attrs.get('user_role')
        if user_role and request and request.user:
            is_admin = request.user.is_superuser or getattr(request.user, 'user_role', None) == 'admin'
            if not is_admin and user_role != getattr(self.instance, 'user_role', None):
                raise serializers.ValidationError({"user_role": "Bạn không có quyền thay đổi vai trò tài khoản."})

        faculty_role = attrs.get('faculty_role')
        faculty = attrs.get('faculty')
        if faculty_role in [Lecturer.FacultyRole.DEAN, Lecturer.FacultyRole.VICE_DEAN]:
            current_faculty = faculty
            if not current_faculty and self.instance and hasattr(self.instance, 'lecturer_profile'):
                current_faculty = self.instance.lecturer_profile.faculty
            if not current_faculty:
                raise serializers.ValidationError({"faculty": "Lãnh đạo Khoa (Trưởng/Phó khoa) bắt buộc phải chọn Khoa trực thuộc."})
        return attrs

    def update(self, instance, validated_data):
        """Cập nhật thông tin người dùng và hồ sơ giảng viên liên quan."""
        has_room = 'room' in validated_data
        has_faculty = 'faculty' in validated_data
        has_faculty_role = 'faculty_role' in validated_data
        room = validated_data.pop('room', None)
        faculty = validated_data.pop('faculty', None)
        faculty_role = validated_data.pop('faculty_role', None)

        with transaction.atomic():
            instance = super().update(instance, validated_data)
            lecturer, _ = Lecturer.objects.get_or_create(user=instance)

            if has_room:
                lecturer.room = room or ""

            if has_faculty:
                lecturer.faculty = faculty

            if has_faculty_role and faculty_role:
                lecturer.faculty_role = faculty_role

            lecturer.save()
            instance.refresh_from_db()
            return instance

class CreditSerializer(serializers.ModelSerializer):
    class Meta:
        model = Credit
        fields = ['id', 'number_theory', 'number_practice', 'hour_self_study']

class SubjectSerializer(serializers.ModelSerializer):
    credit = CreditSerializer(required=True)

    class Meta:
        model = Subject
        fields = ['id', 'name', 'code', 'credit']

    def validate(self, attrs):
        """Kiểm tra mã môn học và tổng số tín chỉ hợp lệ."""
        code = attrs.get('code')
        if code:
            import re
            if not re.match(r'^[A-Z0-9_-]{2,20}$', code.strip()):
                raise serializers.ValidationError({"code": "Mã môn học chỉ được chứa chữ in hoa, số, dấu gạch nối hoặc gạch dưới (2-20 ký tự)."})

        credit_data = attrs.get('credit')
        if credit_data:
            theory = max(0, int(credit_data.get('number_theory', 0)))
            practice = max(0, int(credit_data.get('number_practice', 0)))
            if theory + practice <= 0:
                raise serializers.ValidationError({"credit": "Tổng số tín chỉ lý thuyết và thực hành phải lớn hơn 0."})
        return attrs

    def create(self, validated_data):
        """Tạo môn học mới kèm bản ghi tín chỉ tương ứng."""
        credit_data = validated_data.pop('credit')
        credit_instance = Credit.objects.create(**credit_data)

        subject = Subject.objects.create(credit=credit_instance, **validated_data)
        return subject

    def update(self, instance, validated_data):
        """Cập nhật thông tin môn học và tín chỉ liên kết."""
        credit_data = validated_data.pop('credit', None)

        instance.code = validated_data.get('code', instance.code)
        instance.name = validated_data.get('name', instance.name)
        instance.save()

        if credit_data and instance.credit:
            credit_instance = instance.credit
            credit_instance.number_theory = max(0, int(credit_data.get('number_theory', credit_instance.number_theory)))
            credit_instance.number_practice = max(0, int(credit_data.get('number_practice', credit_instance.number_practice)))
            credit_instance.hour_self_study = max(0, int(credit_data.get('hour_self_study', credit_instance.hour_self_study)))
            credit_instance.save()

        return instance

    def delete(self, instance, validated_data):
        """Placeholder xử lý xóa môn học (không thực thi)."""
        pass

class TrainingProgramBasicSerializer(serializers.ModelSerializer):
    class Meta:
        model = TrainingProgram
        fields = ['id', 'name', 'academic_year']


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

        from services.notify_service import NotifyService
        NotifyService.notify_lecturer_syllabus(
            syllabus,
            f'Bạn được phân công biên soạn đề cương "{syllabus.name}".',
        )
        return syllabus

class AttributeGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = AttributeGroup
        fields = ['id']

class AttributeValueSerializer(serializers.ModelSerializer):
    attribute_group = AttributeGroupSerializer(read_only=True)

    class Meta:
        model = AttributeValue
        fields = ['id', 'name_value', 'attribute_group']

class AttributeValueBasicSerializer(serializers.ModelSerializer):
    class Meta:
        model = AttributeValue
        fields = ['id', 'name_value']

class AttributeGroupListSerializer(serializers.ModelSerializer):
    attribute_values = AttributeValueBasicSerializer(many=True, read_only=True)

    class Meta:
        model = AttributeGroup
        fields = ['id', 'name', 'attribute_values']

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
            'requirement_subject': (RequirementSubjectSerializer, syllabus.subject.required_by_relation.all(), True),

            'objective_outcomes': (CourseObjectiveSerializer, syllabus.course_objectives.all(), True),
            'course_learning_outcomes': (COwithCLOSerializer, syllabus.course_objectives.all(), True),

            'learning_material': (SyllabusLearningMaterialSerializer, syllabus.syllabuslearningmaterial_set.all(),
                                  True),
            'assessment_method': (AssessmentSerializer, syllabus.assessments.all(), True),
            'teaching_sessions': (
                TeachingSessionSerializer,
                syllabus.teaching_sessions.select_related('schedule_group').prefetch_related(
                    'activities',
                    'course_learning_outcomes',
                    'assessments__type_assessment',
                    'learning_materials',
                ).all(),
                True,
            ),
            'teaching_schedule': (
                TeachingSessionSerializer,
                syllabus.teaching_sessions.select_related('schedule_group').prefetch_related(
                    'activities',
                    'course_learning_outcomes',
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

class LecturerInfoSerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(source='user.first_name', read_only=True)
    last_name = serializers.CharField(source='user.last_name', read_only=True)
    email = serializers.CharField(source='user.email', read_only=True)
    faculty = serializers.CharField(source='faculty.name', read_only=True)

    class Meta:
        model = Lecturer
        fields = ['first_name', 'last_name', 'email', 'room', 'faculty']

class TypeRequirementSerializer(serializers.ModelSerializer):
    class Meta:
        model = TypeRequirement
        fields = ['id', 'name']

class RequirementSubjectSerializer(serializers.ModelSerializer):
    subject_id = serializers.CharField(source='require_subject.id', read_only=True)
    subject_name = serializers.CharField(source='require_subject.name', read_only=True)
    requirement_type = TypeRequirementSerializer(source='type_requirement', read_only=True)
    subject_code = serializers.CharField(source='require_subject.code', read_only=True)

    class Meta:
        model = RequirementSubject
        fields = ['subject_id', 'subject_name', 'requirement_type', 'subject_code']

class ProgrammeLearningOutcomeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProgrammeLearningOutcome
        fields = ['id', 'name', 'description']

class CourseObjectiveSerializer(serializers.ModelSerializer):
    programme_learning_outcomes = ProgrammeLearningOutcomeSerializer(many=True, read_only=True)

    class Meta:
        model = CourseObjective
        fields = ['id', 'content', 'programme_learning_outcomes']

class CloPloAssociationSerializer(serializers.ModelSerializer):
    plo_id = serializers.IntegerField(source='plo.id', read_only=True)

    class Meta:
        model = CloPloAssociation
        fields = ['plo_id', 'rating']

class CourseLearningOutcomeSerializer(serializers.ModelSerializer):
    plos = CloPloAssociationSerializer(source='plo_association', many=True, read_only=True)

    class Meta:
        model = CourseLearningOutcome
        fields = ['id', 'content', 'position', 'plos']

class COwithCLOSerializer(serializers.ModelSerializer):
    clos = CourseLearningOutcomeSerializer(source='course_learning_outcomes', many=True, read_only=True)

    class Meta:
        model = CourseObjective
        fields = ['id', 'position', 'clos']

class TypeLearningMaterialSerializer(serializers.ModelSerializer):
    class Meta:
        model = TypeLearningMaterial
        fields = ['id', 'name']

class LearningMaterialSerializer(serializers.ModelSerializer):
    class Meta:
        model = LearningMaterial
        fields = ['id', 'name']

class SyllabusLearningMaterialSerializer(serializers.ModelSerializer):
    type_material = TypeLearningMaterialSerializer(read_only=True)
    id = serializers.IntegerField(source='learning_material.id', read_only=True)
    name = serializers.CharField(source='learning_material.name', read_only=True)

    class Meta:
        model = SyllabusLearningMaterial
        fields = ['id', 'name', 'type_material']

class TypeAssessmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = TypeAssessment
        fields = ['id', 'name']

class MethodAssessmentSerializer(serializers.ModelSerializer):
    course_learning_outcomes = CourseLearningOutcomeSerializer(many=True, read_only=True)

    class Meta:
        model = Method
        fields = ['id', 'name', 'time', 'weight', 'course_learning_outcomes']

class AssessmentSerializer(serializers.ModelSerializer):
    type_assessment = TypeAssessmentSerializer(read_only=True)
    assessment_methods = MethodAssessmentSerializer(many=True, read_only=True)

    class Meta:
        model = Assessment
        fields = ['id', 'type_assessment', 'assessment_methods']

class ScheduleGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScheduleGroup
        fields = ['id', 'name']

class CourseLearningOutcomeBasicSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourseLearningOutcome
        fields = ['id']

class AssessmentBasicSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='type_assessment.name', read_only=True)

    class Meta:
        model = Assessment
        fields = ['id', 'name']

class LearningMaterialBasicSerializer(serializers.ModelSerializer):
    class Meta:
        model = LearningMaterial
        fields = ['id', 'name']

class TeachingSessionActivitySerializer(serializers.ModelSerializer):
    class Meta:
        model = TeachingSessionActivity
        fields = ['id', 'name', 'content', 'hours', 'position']

class TeachingSessionSerializer(serializers.ModelSerializer):
    schedule_group = ScheduleGroupSerializer(read_only=True)
    course_learning_outcomes = CourseLearningOutcomeBasicSerializer(many=True, read_only=True)
    assessments = AssessmentBasicSerializer(many=True, read_only=True)
    learning_materials = LearningMaterialBasicSerializer(many=True, read_only=True)
    session_activities = TeachingSessionActivitySerializer(source='activities', many=True, read_only=True)

    class Meta:
        model = TeachingSession
        fields = ['id', 'session_no', 'content', 'session_activities',
                  'course_learning_outcomes', 'assessments', 'learning_materials', 'schedule_group']

class MajorSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    faculty = FacultySerializer(required=True)

    class Meta:
        model = Major
        fields = ['id', 'name', 'code', 'faculty']
        extra_kwargs = {
            'code': {'validators': []},
            'name': {'validators': []}
        }

    def validate(self, attrs):
        """Kiểm tra định dạng mã chuyên ngành hợp lệ."""
        code = attrs.get('code')
        if code:
            import re
            if not re.match(r'^[A-Z0-9_-]{2,20}$', code.strip()):
                raise serializers.ValidationError({"code": "Mã chuyên ngành chỉ gồm chữ in hoa, số, gạch nối hoặc gạch dưới (2-20 ký tự)."})
        return attrs

    def update(self, instance, validated_data):
        """Cập nhật thông tin chuyên ngành và khoa trực thuộc."""
        faculty_data = validated_data.pop('faculty', None)

        instance.name = validated_data.get('name', instance.name)
        instance.code = validated_data.get('code', instance.code)

        if faculty_data:
            faculty_id = faculty_data.get('id')
            try:
                faculty_instance = Faculty.objects.get(id=faculty_id)
                instance.faculty = faculty_instance
            except Faculty.DoesNotExist:
                raise serializers.ValidationError({"err_msg": "Khoa không tồn tại"})

        instance.save()
        return instance

    def create(self, validated_data):
        """Tạo chuyên ngành mới gắn với khoa đã chọn."""
        faculty_data = validated_data.pop('faculty', None)

        faculty_id = faculty_data.get('id')

        try:
            faculty_instance = Faculty.objects.get(id=faculty_id)
        except Faculty.DoesNotExist:
            raise serializers.ValidationError({"err_msg": "Khoa không tồn tại."})

        return Major.objects.create(faculty=faculty_instance, **validated_data)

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

class TrainingProgramSerializer(serializers.ModelSerializer):
    major = MajorSerializer(required=True)
    inherit_from_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)

    class Meta:
        model = TrainingProgram
        fields = ['id', 'name', 'academic_year', 'major', 'inherit_from_id']

    def validate(self, attrs):
        """Kiểm tra năm học nằm trong khoảng hợp lệ 2000-2100."""
        academic_year = attrs.get('academic_year')
        if academic_year is not None:
            if academic_year < 2000 or academic_year > 2100:
                raise serializers.ValidationError({"academic_year": "Năm học phải nằm trong khoảng từ năm 2000 đến 2100."})
        return attrs

    def update(self, instance, validated_data):
        """Cập nhật chương trình đào tạo và tùy chọn kế thừa đề cương."""
        major_data = validated_data.pop('major', None)
        inherit_from_id = validated_data.pop('inherit_from_id', None)

        instance.name = validated_data.get('name', instance.name)
        instance.academic_year = validated_data.get('academic_year', instance.academic_year)

        if major_data:
            try:
                major_instance = Major.objects.get(id=major_data['id'])
                instance.major = major_instance
            except Major.DoesNotExist:
                raise serializers.ValidationError({"err_msg": "Chuyên ngành không tồn tại."})

        instance.save()

        if inherit_from_id:
            try:
                old_program = TrainingProgram.objects.get(id=inherit_from_id)
                old_syllabuses = old_program.syllabuses.all()
                instance.syllabuses.set(old_syllabuses)
            except TrainingProgram.DoesNotExist:
                pass

        return instance

    def create(self, validated_data):
        """Tạo chương trình đào tạo mới và kế thừa đề cương nếu có."""
        major_data = validated_data.pop('major')
        inherit_from_id = validated_data.pop('inherit_from_id', None)

        try:
            major_instance = Major.objects.get(id=major_data['id'])
        except Major.DoesNotExist:
            raise serializers.ValidationError({"err_msg": "Chuyên ngành không tồn tại."})
        program = TrainingProgram.objects.create(major=major_instance, **validated_data)
        if inherit_from_id:
            try:
                old_program = TrainingProgram.objects.get(id=inherit_from_id)
                old_syllabuses = old_program.syllabuses.all()
                program.syllabuses.set(old_syllabuses)
            except TrainingProgram.DoesNotExist:
                pass

        return program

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

    class Meta:
        model = TemplateSyllabus
        fields = ['id', 'name', 'version', 'is_active', 'layout_published_at', 'status']


class TemplateSyllabusSerializer(serializers.ModelSerializer):
    main_sections = TemplateMainSectionSerializer(many=True)
    status = serializers.ReadOnlyField()

    class Meta:
        model = TemplateSyllabus
        fields = ['id', 'name', 'version', 'is_active', 'layout_published_at', 'status', 'main_sections']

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


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['id', 'message', 'redirect_url', 'is_read', 'created_at']
        read_only_fields = ['id', 'message', 'redirect_url', 'created_at']


