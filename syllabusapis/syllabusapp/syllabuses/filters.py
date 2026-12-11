import django_filters
from django.db.models import Q, Value, CharField
from django.db.models.functions import Concat

from syllabuses.models import (
    Faculty,
    LearningMaterial,
    Lecturer,
    Major,
    ProgrammeLearningOutcome,
    Subject,
    Syllabus,
    TemplateSyllabus,
    TrainingProgram,
    User,
)


class SyllabusFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="custom_search")
    status = django_filters.CharFilter(field_name='status', lookup_expr='iexact')
    training_program = django_filters.NumberFilter(field_name='training_programs__id', distinct=True)
    subject = django_filters.NumberFilter(field_name='subject__id')
    lecturer = django_filters.NumberFilter(field_name='lecturer__id')
    lecturer_user = django_filters.NumberFilter(field_name='lecturer__user__id')

    class Meta:
        model = Syllabus
        fields = ['faculty', 'subject', 'status', 'training_program', 'lecturer', 'lecturer_user', 'q']

    def custom_search(self, queryset, name, value):
        """Tìm đề cương theo tên, môn học, mã môn hoặc giảng viên."""
        if not value:
            return queryset
        return queryset.filter(
            Q(name__icontains=value) |
            Q(subject__name__icontains=value) |
            Q(subject__code__icontains=value) |
            Q(lecturer__user__first_name__icontains=value) |
            Q(lecturer__user__last_name__icontains=value)
        )

class LecturerFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="custom_search")

    class Meta:
        model = Lecturer
        fields = ['q']

    def custom_search(self, queryset, name, value):
        """Tìm giảng viên theo họ tên, username hoặc email."""
        return queryset.annotate(
            full_name=Concat("user__last_name", Value(" "), "user__first_name", output_field=CharField())
        ).filter(
            Q(full_name__icontains=value) |
            Q(user__first_name__icontains=value) |
            Q(user__last_name__icontains=value) |
            Q(user__username__icontains=value) |
            Q(user__email__icontains=value)
        )

class UserFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method='custom_search')
    user_role = django_filters.ChoiceFilter(choices=User.UserRole.choices)
    is_active = django_filters.BooleanFilter(field_name='is_active')

    class Meta:
        model = User
        fields = ['q', 'user_role', 'is_active']

    def custom_search(self, queryset, name, value):
        """Tìm người dùng theo họ tên, username hoặc email."""
        return queryset.annotate(
            full_name=Concat("first_name", Value(" "), "last_name")
        ).filter(
            Q(full_name__icontains=value) |
            Q(first_name__icontains=value) |
            Q(last_name__icontains=value) |
            Q(username__icontains=value) |
            Q(email__icontains=value)
        )


class SubjectFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method='custom_search')

    class Meta:
        model = Subject
        fields = ['q']

    def custom_search(self, queryset, name, value):
        """Tìm môn học theo mã định danh hoặc tên môn."""
        return queryset.filter(
            Q(id__icontains=value) | Q(name__icontains=value)
        )


class LearningMaterialsFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(field_name='name', lookup_expr='icontains')

    class Meta:
        model = LearningMaterial
        fields = ['q']


class FacultyFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="custom_search")

    class Meta:
        model = Faculty
        fields = ["q"]

    def custom_search(self, queryset, name, value):
        """Tìm khoa theo tên."""
        if not value:
            return queryset
        return queryset.filter(name__icontains=value)


class MajorFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="custom_search")
    faculty = django_filters.NumberFilter(field_name="faculty__id")

    class Meta:
        model = Major
        fields = ["q", "faculty"]

    def custom_search(self, queryset, name, value):
        """Tìm ngành đào tạo theo tên."""
        if not value:
            return queryset
        return queryset.filter(name__icontains=value)


class TrainingProgramFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="custom_search")
    major = django_filters.NumberFilter(field_name="major__id")

    class Meta:
        model = TrainingProgram
        fields = ["q", "major"]

    def custom_search(self, queryset, name, value):
        """Tìm chương trình đào tạo theo tên hoặc khóa học."""
        if not value:
            return queryset
        return queryset.filter(
            Q(name__icontains=value) | Q(academic_year__icontains=value)
        )


class ProgrammeLearningOutcomeFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="custom_search")

    class Meta:
        model = ProgrammeLearningOutcome
        fields = ["q"]

    def custom_search(self, queryset, name, value):
        """Tìm chuẩn đầu ra chương trình theo tên hoặc mô tả."""
        if not value:
            return queryset
        return queryset.filter(
            Q(name__icontains=value) | Q(description__icontains=value)
        )


class TemplateFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="custom_search")

    class Meta:
        model = TemplateSyllabus
        fields = ["q"]

    def custom_search(self, queryset, name, value):
        """Tìm biểu mẫu đề cương theo tên hoặc phiên bản."""
        if not value:
            return queryset
        return queryset.filter(
            Q(name__icontains=value) | Q(version__icontains=value)
        )

