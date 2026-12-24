import os

from cloudinary.models import CloudinaryField
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.utils import timezone

def template_upload_path(instance, filename):
    """Trả về đường dẫn lưu file mẫu DOCX gốc."""
    return os.path.join('templates', 'docx', filename)

def template_clean_upload_path(instance, filename):
    """Upload path riêng cho file DOCX đã được làm sạch (Chiến lược A)."""
    base, ext = os.path.splitext(filename)
    return os.path.join('templates', 'docx', f'{base}_clean{ext}')

class BaseModel(models.Model):
    name = models.CharField(max_length=100)
    created_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True

    def __str__(self):
        return self.name

class AttributeGroup(BaseModel):
    pass

class AttributeValue(models.Model):
    name_value = models.CharField(max_length=50)
    attribute_group = models.ForeignKey(AttributeGroup, on_delete=models.CASCADE, related_name='attribute_values')

class Faculty(BaseModel):
    name = models.CharField(max_length=100, unique=True)

class Lecturer(models.Model):
    class FacultyRole(models.TextChoices):
        LECTURER = 'lecturer', 'Giảng viên'
        DEAN = 'dean', 'Trưởng khoa'
        VICE_DEAN = 'vice_dean', 'Phó trưởng khoa'
        HEAD_OF_DEPT = 'head_of_dept', 'Trưởng bộ môn'
    created_date = models.DateTimeField(auto_now_add=True)
    user = models.OneToOneField('User', on_delete=models.CASCADE, related_name='lecturer_profile')
    room = models.CharField(max_length=200, null=True, blank=True)
    faculty = models.ForeignKey(Faculty, on_delete=models.SET_NULL, null=True, blank=True, related_name='lecturers')
    faculty_role = models.CharField(
        max_length=30,
        choices=FacultyRole.choices,
        default=FacultyRole.LECTURER,
        verbose_name="Vai trò trong Khoa",
    )
    signature_image = models.ImageField(
        upload_to='signatures/profiles/',
        null=True,
        blank=True,
        verbose_name="Ảnh chữ ký cá nhân",
    )

    @property
    def is_leader(self):
        """Kiểm tra giảng viên có phải trưởng khoa hoặc phó trưởng khoa."""
        return self.faculty_role in [self.FacultyRole.DEAN, self.FacultyRole.VICE_DEAN]

class Major(BaseModel):
    name = models.CharField(max_length=150, unique=True)
    code = models.CharField(max_length=50, unique=True)
    faculty = models.ForeignKey(Faculty, on_delete=models.CASCADE, related_name='majors')

class TrainingProgram(BaseModel):
    name = models.CharField(max_length=150)
    academic_year = models.IntegerField()
    major = models.ForeignKey(Major, on_delete=models.CASCADE, related_name='training_programs')
    syllabuses = models.ManyToManyField('Syllabus', through='TrainingProgramSyllabus', related_name='training_programs')

class Credit(models.Model):
    number_theory = models.IntegerField()
    number_practice = models.IntegerField()
    hour_self_study = models.IntegerField()

    def get_total_credit(self):
        """Tính tổng số tín chỉ lý thuyết và thực hành."""
        return self.number_theory + self.number_practice

    def __str__(self):
        return f"TC: {self.get_total_credit()} (LT: {self.number_theory} - TH: {self.number_practice}) HOURS: {self.hour_self_study}"

class Subject(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100, unique=True)
    credit = models.OneToOneField(Credit, on_delete=models.CASCADE, related_name='subject')

    def __str__(self):
        return self.name

class TypeRequirement(BaseModel):
    name = models.CharField(max_length=30, unique=True)

class RequirementSubject(models.Model):
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='required_by_relation')
    require_subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='required_relation')
    type_requirement = models.ForeignKey(TypeRequirement, on_delete=models.CASCADE, related_name='requirement_subjects')

class ProgrammeLearningOutcome(BaseModel):
    description = models.TextField()

class CourseObjective(models.Model):
    content = models.TextField()
    position = models.IntegerField()
    syllabus = models.ForeignKey('Syllabus', on_delete=models.CASCADE, related_name='course_objectives')
    programme_learning_outcomes = models.ManyToManyField(ProgrammeLearningOutcome,
                                                         through='CourseObjectiveProgrammeLearningOutcome',
                                                         related_name='course_objectives')

    class Meta:
        ordering = ['position']

class CourseLearningOutcome(models.Model):
    content = models.TextField()
    position = models.IntegerField()
    course_objective = models.ForeignKey(CourseObjective, on_delete=models.CASCADE,
                                         related_name='course_learning_outcomes')
    plos = models.ManyToManyField(ProgrammeLearningOutcome, through='CloPloAssociation', related_name='clos')

class CloPloAssociation(models.Model):
    clo = models.ForeignKey(CourseLearningOutcome, on_delete=models.CASCADE, related_name='plo_association')
    plo = models.ForeignKey(ProgrammeLearningOutcome, on_delete=models.CASCADE, related_name='clo_association')
    rating = models.IntegerField()

class TemplateSyllabus(BaseModel):
    name = models.CharField(max_length=100)
    version = models.CharField(max_length=20, default="v1.0")
    file = models.FileField(
        upload_to=template_upload_path, verbose_name="File mẫu DOCX",
        null=True, blank=True,
    )
    file_clean = models.FileField(
        upload_to=template_clean_upload_path,
        verbose_name="File mẫu DOCX đã làm sạch (Chiến lược A)",
        null=True, blank=True,
    )
    block_layout = models.JSONField(
        verbose_name="Cấu hình Block Style (JSON)",
        null=True, blank=True,
        help_text=(
            "Schema V3: named_styles, header_footer, label_overrides, "
            "column_styles, table_types, table_structures. "
            "Xem docs/spec/README.md §6.1 để biết cấu trúc đầy đủ."
        ),
    )
    layout_published_at = models.DateTimeField(
        verbose_name="Thời điểm Publish Block Layout gần nhất",
        null=True, blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=False)
    parent = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        unique_together = ('name', 'version')

    def __str__(self):
        return f"{self.name} ({self.version})"

    def save(self, *args, **kwargs):
        """Lưu bản ghi biểu mẫu đề cương vào cơ sở dữ liệu."""
        super().save(*args, **kwargs)

    @property
    def is_published(self) -> bool:
        """Kiểm tra biểu mẫu đã được kích hoạt hoặc xuất bản layout chưa."""
        return bool(self.is_active or self.layout_published_at)

    @property
    def status(self) -> str:
        """Trả về trạng thái hiển thị của biểu mẫu (Published hoặc Draft)."""
        return "Published" if self.is_published else "Draft"


class TemplateBlock(BaseModel):
    """
    Lưu XML template cho từng mục trong template.
    Mỗi block tương ứng với 1 sub-section trong Template Builder.
    """

    BLOCK_TYPE_CHOICES = [
        ('text', 'Text'),
        ('selection', 'Selection'),
        ('table', 'Table'),
        ('reference', 'Reference'),
    ]

    template = models.ForeignKey(
        TemplateSyllabus,
        on_delete=models.CASCADE,
        related_name='blocks',
    )
    sub_section = models.OneToOneField(
        'TemplateSubSection',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='block',
        help_text="Liên kết 1-1 tới tiểu mục tương ứng trong Template Builder",
    )
    code = models.CharField(
        max_length=50,
        help_text="Mã block, auto-generate theo thứ tự: BLOCK_001",
    )
    name = models.CharField(
        max_length=200,
        help_text="Tên hiển thị (VD: 'Số tín chỉ')",
    )
    block_type = models.CharField(
        max_length=20,
        choices=BLOCK_TYPE_CHOICES,
    )
    xml_template = models.TextField(
        help_text="XML snippet với {{VARIABLES}}",
    )
    style_config = models.JSONField(
        default=dict,
        help_text="Cấu hình style: font, size, align, bold...",
    )
    reference_class = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        help_text="Class render cho reference (VD: 'CreditRenderer')",
    )
    config = models.JSONField(
        default=dict,
        help_text="Config riêng: display_type, symbol_style, table_code...",
    )
    position = models.IntegerField(default=1)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['position']
        unique_together = ('template', 'code')

    def __str__(self):
        return f"{self.template.name} — {self.code}: {self.name}"


def generate_custom_column_key(template_id, table_code):
    """
    Sinh key duy nhất theo template và table.
    Format: custom_{table_code}_{counter:03d}
    Key KHÔNG BAO GIỜ thay đổi sau khi tạo.
    """
    count = CustomColumn.objects.filter(
        template_id=template_id,
        table_code=table_code,
    ).count()
    return f"custom_{table_code}_{count + 1:03d}"


class CustomColumn(BaseModel):
    """
    Định nghĩa cột tùy biến do Chuyên viên tự tạo.
    Chỉ lưu metadata, không lưu giá trị.
    Giới hạn 10 custom column / bảng (BR-03).
    """

    COLUMN_TYPE_CHOICES = [
        ('text', 'Text'),
        ('int', 'Integer'),
        ('decimal', 'Decimal'),
    ]

    template = models.ForeignKey(
        TemplateSyllabus,
        on_delete=models.CASCADE,
        related_name='custom_columns',
    )
    table_code = models.CharField(
        max_length=50,
        help_text="Mã bảng: 'credit', 'requirement_subject', 'lecturer_info'",
    )
    level = models.CharField(
        max_length=50,
        default='root',
        help_text="Tầng áp dụng: root | clos | methods",
    )
    column_key = models.CharField(
        max_length=50,
        help_text="Auto-generate: 'custom_credit_001'",
    )
    column_label = models.CharField(
        max_length=100,
        help_text="Tên hiển thị, user editable",
    )
    column_type = models.CharField(
        max_length=20,
        choices=COLUMN_TYPE_CHOICES,
        default='text',
    )
    default_value = models.CharField(max_length=255, blank=True)
    position = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ('template', 'table_code', 'column_key')
        ordering = ['table_code', 'position']

    def __str__(self):
        return f"{self.template.name} / {self.table_code} / {self.column_key}: {self.column_label}"


class CustomColumnValue(models.Model):
    """
    Lưu giá trị của custom column cho từng record cụ thể.
    object_id lưu dạng string (không phải int) để hỗ trợ mọi loại PK.
    """

    column = models.ForeignKey(
        CustomColumn,
        on_delete=models.CASCADE,
        related_name='values',
    )
    object_id = models.CharField(
        max_length=50,
        help_text="ID của record: credit.id, subject_id, clo.id... (lưu dạng string)",
    )
    value = models.TextField(blank=True)

    class Meta:
        unique_together = ('column', 'object_id')
        indexes = [
            models.Index(fields=['column', 'object_id']),
        ]

    def __str__(self):
        return f"{self.column.column_key}[{self.object_id}] = {self.value}"


class TemplateMainSection(BaseModel):
    template = models.ForeignKey(TemplateSyllabus, on_delete=models.CASCADE, related_name='main_sections')
    code = models.CharField(max_length=50)
    position = models.IntegerField(default=1)

    class Meta:
        unique_together = ('template', 'code')
        ordering = ['position']

class TemplateSubSection(BaseModel):
    main_section = models.ForeignKey(TemplateMainSection, on_delete=models.CASCADE, related_name='sub_sections')
    type = models.CharField(max_length=50)
    code = models.CharField(max_length=50)
    position = models.IntegerField(default=1)

    class Meta:
        ordering = ['position']

class TemplateTextSubSection(TemplateSubSection):
    display_mode = models.CharField(max_length=50, default="textarea", null=True, blank=True)
    place_holder = models.CharField(max_length=100, null=True, blank=True)

class TemplateTableSubSection(TemplateSubSection):
    table_schema = models.JSONField(null=True, blank=True)

class TemplateSelectionSubSection(TemplateSubSection):
    attribute_group_id = models.IntegerField(null=True, blank=True)



class Syllabus(BaseModel):
    class Status(models.TextChoices):
        DRAFT = 'Draft', 'Bản nháp'
        SUBMITTED = 'Submitted', 'Chờ phê duyệt'
        APPROVED = 'Approved', 'Đã phê duyệt'
        REJECTED = 'Rejected', 'Từ chối'

    name = models.CharField(max_length=100, null=True, blank=True)
    version = models.CharField(max_length=20, default="v1.0")
    parent = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='clones')
    status = models.CharField(max_length=100, choices=Status.choices, default=Status.DRAFT, null=True, blank=True)
    created_date = models.DateTimeField(default=timezone.now)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='syllabuses')
    faculty = models.ForeignKey(Faculty, on_delete=models.CASCADE, related_name='syllabuses')
    lecturer = models.ForeignKey(Lecturer, on_delete=models.CASCADE, related_name='syllabuses')
    template = models.ForeignKey(TemplateSyllabus, on_delete=models.CASCADE, related_name='syllabuses')
    start_date_edition = models.DateTimeField(default=timezone.now)
    end_date_edition = models.DateTimeField(default=timezone.now)
    edit_date = models.CharField(max_length=100, null=True, blank=True)
    learning_materials_rel = models.ManyToManyField('LearningMaterial', through='SyllabusLearningMaterial',
                                                    related_name='syllabuses_rel')
    revision = models.IntegerField(default=1)
    approved_by = models.ForeignKey('User', on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_syllabuses')
    approved_date = models.DateTimeField(null=True, blank=True)

    @property
    def is_approved(self) -> bool:
        """Kiểm tra đề cương đã được phê duyệt và có người duyệt."""
        return bool(self.status in [self.Status.APPROVED, 'Approved'] and self.approved_by_id)


class SyllabusSignature(models.Model):
    class SignatureRole(models.TextChoices):
        LECTURER = 'lecturer', 'Giảng viên biên soạn'
        FACULTY_DEAN = 'faculty_dean', 'Phụ trách khoa'

    class SignatureStatus(models.TextChoices):
        PENDING = 'pending', 'Chờ ký'
        SIGNED = 'signed', 'Đã ký'
        REJECTED = 'rejected', 'Từ chối'

    syllabus = models.ForeignKey(Syllabus, on_delete=models.CASCADE, related_name='signatures')
    signer = models.ForeignKey('User', on_delete=models.CASCADE, related_name='syllabus_signatures')
    role = models.CharField(max_length=30, choices=SignatureRole.choices)
    signature_image = models.ImageField(upload_to='signatures/syllabuses/', null=True, blank=True)
    signer_name = models.CharField(max_length=150)
    signer_title = models.CharField(max_length=150)
    status = models.CharField(max_length=20, choices=SignatureStatus.choices, default=SignatureStatus.SIGNED)
    signed_at = models.DateTimeField(auto_now_add=True)
    comments = models.TextField(null=True, blank=True)

    class Meta:
        unique_together = ('syllabus', 'role')
        ordering = ['signed_at']

    def __str__(self):
        return f"{self.syllabus_id} - {self.get_role_display()}: {self.signer_name} ({self.status})"

class TypeLearningMaterial(BaseModel):
    name = models.CharField(max_length=100, unique=True)

class LearningMaterial(BaseModel):
    name = models.CharField(max_length=255, unique=True)

class TypeAssessment(BaseModel):
    def __str__(self):
        return self.name

class Assessment(models.Model):
    syllabus = models.ForeignKey(Syllabus, on_delete=models.CASCADE, related_name='assessments')
    type_assessment = models.ForeignKey(TypeAssessment, on_delete=models.CASCADE, related_name='assessments')

class Method(BaseModel):
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name='assessment_methods')
    time = models.TextField(null=True, blank=True)
    weight = models.IntegerField(null=True, blank=True)
    course_learning_outcomes = models.ManyToManyField(CourseLearningOutcome, through='MethodCourseLearningOutcome',
                                                      related_name='methods')

class MainSection(BaseModel):
    code = models.CharField(max_length=50)
    position = models.IntegerField(default=1)
    syllabus = models.ForeignKey(Syllabus, on_delete=models.CASCADE, related_name='main_sections')

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['code', 'syllabus'], name='uq_code_per_syllabus')
        ]
        ordering = ['position']

class SubSection(BaseModel):
    position = models.IntegerField(default=1)
    type = models.CharField(max_length=50)
    code = models.CharField(max_length=50)
    main_section = models.ForeignKey(MainSection, on_delete=models.CASCADE, related_name='sub_sections')
    requires_update = models.BooleanField(default=False)
    class Meta:
        ordering = ['position']

class TextSubSection(SubSection):
    content = models.TextField(null=True, blank=True)
    display_mode = models.CharField(max_length=50, default="textarea", null=True, blank=True)
    place_holder = models.CharField(max_length=100, null=True, blank=True)

class SelectionSubSection(SubSection):
    attribute_group = models.ForeignKey(AttributeGroup, on_delete=models.CASCADE, related_name='selection_sub_sections')
    selected_values = models.ManyToManyField(AttributeValue, through='SubSectionAttributeValue')

class ReferenceSubSection(SubSection):
    pass

class TableSubSection(SubSection):
    data = models.JSONField()

class ScheduleGroup(BaseModel):
    pass

class TeachingSession(models.Model):
    syllabus = models.ForeignKey(Syllabus, on_delete=models.CASCADE, related_name='teaching_sessions')
    schedule_group = models.ForeignKey(ScheduleGroup, on_delete=models.CASCADE, related_name='teaching_sessions')
    session_no = models.IntegerField()
    content = models.TextField()

    course_learning_outcomes = models.ManyToManyField(CourseLearningOutcome,
                                                      through='TeachingSessionCourseLearningOutcome')
    assessments = models.ManyToManyField(Assessment, through='TeachingSessionAssessment')
    learning_materials = models.ManyToManyField(LearningMaterial, through='TeachingSessionLearningMaterial')

    class Meta:
        ordering = ['session_no']

    @property
    def session_activities(self):
        """Trả về danh sách hoạt động dạy học của buổi học."""
        return self.activities.all()

class TeachingSessionActivity(models.Model):
    teaching_session = models.ForeignKey(
        TeachingSession, on_delete=models.CASCADE, related_name='activities'
    )
    name = models.CharField(max_length=150)
    content = models.TextField(null=True, blank=True)
    hours = models.FloatField(default=0)
    position = models.PositiveIntegerField(default=0)
    created_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['position', 'id']

    def __str__(self):
        return f"Session {self.teaching_session_id} - {self.name}: {self.hours}h"

class SyllabusLearningMaterial(models.Model):
    syllabus = models.ForeignKey(Syllabus, on_delete=models.CASCADE)
    learning_material = models.ForeignKey(LearningMaterial, on_delete=models.CASCADE)
    type_material = models.ForeignKey(TypeLearningMaterial, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('syllabus', 'learning_material')

class SubSectionAttributeValue(models.Model):
    subsection = models.ForeignKey(SelectionSubSection, on_delete=models.CASCADE)
    attribute_value = models.ForeignKey(AttributeValue, on_delete=models.CASCADE)

class CourseObjectiveProgrammeLearningOutcome(models.Model):
    course_objective = models.ForeignKey(CourseObjective, on_delete=models.CASCADE)
    programme_learning_outcome = models.ForeignKey(ProgrammeLearningOutcome, on_delete=models.CASCADE)

class TrainingProgramSyllabus(models.Model):
    training_program = models.ForeignKey(TrainingProgram, on_delete=models.CASCADE)
    syllabus = models.ForeignKey(Syllabus, on_delete=models.CASCADE)

class MethodCourseLearningOutcome(models.Model):
    method = models.ForeignKey(Method, on_delete=models.CASCADE)
    clo = models.ForeignKey(CourseLearningOutcome, on_delete=models.CASCADE)

class TeachingSessionCourseLearningOutcome(models.Model):
    teaching_session = models.ForeignKey(TeachingSession, on_delete=models.CASCADE)
    clo = models.ForeignKey(CourseLearningOutcome, on_delete=models.CASCADE)

class TeachingSessionAssessment(models.Model):
    teaching_session = models.ForeignKey(TeachingSession, on_delete=models.CASCADE)
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE)

class TeachingSessionLearningMaterial(models.Model):
    teaching_session = models.ForeignKey(TeachingSession, on_delete=models.CASCADE)
    learning_material = models.ForeignKey(LearningMaterial, on_delete=models.CASCADE)

class User(AbstractUser):
    class UserRole(models.TextChoices):
        ADMIN = 'admin'
        USER = 'user'
        SPECIALIST = 'specialist'

    active = models.BooleanField(default=True)
    joined_date = models.DateTimeField(default=timezone.now)
    avatar = CloudinaryField('image', null=True)
    user_role = models.CharField(choices=UserRole.choices, max_length=20, default=UserRole.USER)


class Notification(models.Model):
    """Lưu trữ thông báo cho người dùng (chứa message và link điều hướng)."""

    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    message = models.CharField(max_length=500)
    redirect_url = models.CharField(max_length=255, blank=True, default='')
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']
        # [Kỹ thuật: Composite Database Index]
        # Đánh chỉ mục ghép theo thứ tự (recipient, is_read, -created_at) giúp
        # MySQL tăng tốc cả truy vấn đếm chưa đọc lẫn phân trang mới nhất theo
        # từng user mà không phải quét toàn bảng (Full Table Scan).
        indexes = [
            models.Index(fields=['recipient', 'is_read', '-created_at']),
        ]

    def __str__(self):
        return f"Notify[{self.recipient_id}]: {self.message[:40]}"

@receiver(post_delete, sender=CourseObjective)
def reorder_objectives_on_delete(sender, instance, **kwargs):
    """Đánh lại thứ tự các mục tiêu môn học còn lại sau khi xóa."""
    remaining_objectives = CourseObjective.objects.filter(syllabus=instance.syllabus).order_by('position')
    for index, obj in enumerate(remaining_objectives, start=1):
        if obj.position != index:
            obj.position = index
            obj.save(update_fields=['position'])

@receiver(post_delete, sender=CourseLearningOutcome)
def reorder_clos_on_delete(sender, instance, **kwargs):
    """Đánh lại thứ tự các CLO còn lại sau khi xóa."""
    remaining_clos = CourseLearningOutcome.objects.filter(course_objective=instance.course_objective).order_by(
        'position')
    for index, obj in enumerate(remaining_clos, start=1):
        if obj.position != index:
            obj.position = index
            obj.save(update_fields=['position'])

@receiver(post_save, sender=TemplateSyllabus)
def on_template_activated(sender, instance, created, **kwargs):
    """
    Observer lắng nghe sự kiện: Kích hoạt đồng bộ khi Template được lưu
    và cờ is_active = True.
    """
    if not instance.is_active:
        return
    update_fields = kwargs.get('update_fields')
    if update_fields:
        ignored_fields = {'block_layout', 'file_clean', 'layout_published_at'}
        if set(update_fields).issubset(ignored_fields):
            return

    from services.template.synchronize_service import TemplateSyncService
    TemplateSyncService.sync(instance)