"""Views danh mục đào tạo (Khoa, Ngành, Môn học, CTĐT, Học liệu, Thuộc tính)."""
from django.db.models import Q
from django.db.models.functions import Length
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import (
    generics,
    mixins,
    permissions,
    status,
    viewsets,
)
from rest_framework.decorators import action
from rest_framework.response import Response
from syllabuses import perms
from syllabuses.filters import (
    FacultyFilter,
    LearningMaterialsFilter,
    MajorFilter,
    ProgrammeLearningOutcomeFilter,
    SubjectFilter,
    TrainingProgramFilter,
)
from syllabuses.models import (
    AttributeGroup,
    AttributeValue,
    Faculty,
    LearningMaterial,
    Major,
    ProgrammeLearningOutcome,
    ScheduleGroup,
    Subject,
    Syllabus,
    TrainingProgram,
    TypeLearningMaterial,
    TypeRequirement,
)
from syllabuses.paginators import (
    FacultyPagination,
    LearningMaterialsPagination,
    MajorPagination,
    ProgrammeLearningOutcomePagination,
    SubjectsPagination,
    TrainingPagination,
)
from syllabuses.serializer import (
    AttributeGroupListSerializer,
    FacultySerializer,
    LearningMaterialSerializer,
    MajorSerializer,
    ProgrammeLearningOutcomeSerializer,
    ScheduleGroupSerializer,
    SubjectSerializer,
    SyllabusBasicSerializer,
    TrainingProgramSerializer,
    TypeRequirementSerializer,
)

from services.cache_service import CachedCatalogMixin

class FacultyView(CachedCatalogMixin, mixins.ListModelMixin,
               mixins.CreateModelMixin,
               mixins.UpdateModelMixin,
               mixins.DestroyModelMixin,
               viewsets.GenericViewSet):
    queryset = Faculty.objects.all()
    serializer_class = FacultySerializer
    pagination_class = FacultyPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = FacultyFilter
    http_method_names = ['get', 'post', 'patch', 'delete']
    cache_prefix = "catalog:faculties"
    cache_timeout = 600

    def get_permissions(self):
        """Yêu cầu quyền Admin khi thay đổi dữ liệu khoa, còn lại chỉ cần đăng nhập."""
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [perms.IsAdmin()]
        return [permissions.IsAuthenticated()]


class SubjectView(mixins.ListModelMixin,
               mixins.CreateModelMixin,
               mixins.UpdateModelMixin,
               mixins.DestroyModelMixin,
               viewsets.GenericViewSet):
    queryset = Subject.objects.all()
    serializer_class = SubjectSerializer
    pagination_class = SubjectsPagination
    http_method_names = ['get', 'post', 'patch', 'delete']

    def get_permissions(self):
        """Yêu cầu quyền Admin khi thay đổi môn học, còn lại chỉ cần đăng nhập."""
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [perms.IsAdmin()]
        return [permissions.IsAuthenticated()]
    filter_backends = [DjangoFilterBackend]
    filterset_class = SubjectFilter


class MajorView(CachedCatalogMixin, mixins.ListModelMixin,
               mixins.CreateModelMixin,
               mixins.UpdateModelMixin,
               mixins.DestroyModelMixin,
               viewsets.GenericViewSet):
    queryset = Major.objects.all()
    serializer_class = MajorSerializer
    pagination_class = MajorPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = MajorFilter
    http_method_names = ['get', 'post', 'patch', 'delete']
    permission_classes = [perms.IsAdmin]
    cache_prefix = "catalog:majors"
    cache_timeout = 600

    def create(self, request, *args, **kwargs):
        """Tạo mới chuyên ngành đào tạo sau khi xác thực dữ liệu."""
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            self.invalidate_catalog_cache()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def update(self, request, *args, **kwargs):
        """Cập nhật thông tin chuyên ngành đào tạo."""
        instance = self.get_object()
        serializer = self.get_serializer(
            instance,
            data=request.data,
            partial=kwargs.get("partial", False)
        )

        if serializer.is_valid():
            serializer.save()
            self.invalidate_catalog_cache()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class TrainingProgramView(mixins.ListModelMixin,
               mixins.CreateModelMixin,
               mixins.UpdateModelMixin,
               mixins.DestroyModelMixin,
               viewsets.GenericViewSet):
    queryset = TrainingProgram.objects.all()
    serializer_class = TrainingProgramSerializer
    pagination_class = TrainingPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = TrainingProgramFilter
    http_method_names = ['get', 'post', 'patch', 'delete']

    def get_permissions(self):
        """Yêu cầu quyền Admin khi thay đổi CTĐT, còn lại chỉ cần đăng nhập."""
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [perms.IsAdmin()]
        return [permissions.IsAuthenticated()]

    @action(detail=True, methods=['get'], url_path="syllabuses")
    def get_program_syllabuses(self, request, pk=None):
        """Lấy danh sách đề cương thuộc CTĐT có lọc quyền và tìm kiếm."""
        user = self.request.user
        program = get_object_or_404(TrainingProgram, pk=pk)
        syllabuses = Syllabus.objects.filter(
            trainingprogramsyllabus__training_program=program
        ).select_related(
            'subject', 'faculty', 'lecturer__user', 'approved_by'
        ).prefetch_related('training_programs')

        if not (user.is_superuser or getattr(user, 'user_role', None) in ['admin', 'specialist']):
            lecturer = getattr(user, 'lecturer_profile', None)
            if lecturer and lecturer.is_leader and lecturer.faculty_id:
                syllabuses = syllabuses.filter(Q(lecturer__user=user) | Q(faculty_id=lecturer.faculty_id))
            else:
                syllabuses = syllabuses.filter(lecturer__user=user)

        q = self.request.query_params.get('q')
        if q:
            syllabuses = syllabuses.filter(
                Q(name__icontains=q) |
                Q(subject__name__icontains=q) |
                Q(subject__code__icontains=q) |
                Q(lecturer__user__first_name__icontains=q) |
                Q(lecturer__user__last_name__icontains=q)
            )

        faculty_id = self.request.query_params.get('faculty')
        if faculty_id:
            syllabuses = syllabuses.filter(faculty_id=faculty_id)

        subject_id = self.request.query_params.get('subject')
        if subject_id:
            syllabuses = syllabuses.filter(subject_id=subject_id)

        syllabuses = syllabuses.order_by('-created_date', '-id')
        page = self.paginate_queryset(syllabuses)
        if page is not None:
            serializer = SyllabusBasicSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = SyllabusBasicSerializer(syllabuses, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class AttributeGroupView(CachedCatalogMixin, viewsets.ModelViewSet):
    queryset = AttributeGroup.objects.prefetch_related('attribute_values').all().order_by('id')
    serializer_class = AttributeGroupListSerializer
    pagination_class = None
    cache_prefix = "catalog:attribute_groups"
    cache_timeout = 900

    def get_permissions(self):
        """Cho phép đăng nhập xem nhóm thuộc tính, quản trị viên mới được sửa."""
        if self.action in ['list', 'retrieve']:
            return [permissions.IsAuthenticated()]
        return [(perms.IsAdmin | perms.IsSpecialist)()]

    @staticmethod
    def _extract_initial_values(raw_values):
        """Chuẩn hóa và loại bỏ trùng lặp danh sách giá trị khởi tạo."""
        if not isinstance(raw_values, list):
            return []
        result = []
        seen = set()
        for item in raw_values:
            val_text = str(item).strip()
            if not val_text or val_text.lower() in seen:
                continue
            seen.add(val_text.lower())
            result.append(val_text)
        return result

    def create(self, request, *args, **kwargs):
        """Tạo mới nhóm thuộc tính kèm danh sách giá trị khởi tạo (bắt buộc >= 1)."""
        name = request.data.get('name', '').strip()
        if not name:
            return Response({'err_msg': 'Tên nhóm danh mục không được để trống.'}, status=status.HTTP_400_BAD_REQUEST)
        if AttributeGroup.objects.filter(name__iexact=name).exists():
            return Response({'err_msg': f'Nhóm danh mục "{name}" đã tồn tại.'}, status=status.HTTP_409_CONFLICT)

        clean_values = self._extract_initial_values(request.data.get('values', []))
        if not clean_values:
            return Response(
                {'err_msg': 'Nhóm danh mục phải có ít nhất 1 giá trị.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        group = AttributeGroup.objects.create(name=name)
        for val_text in clean_values:
            AttributeValue.objects.create(attribute_group=group, name_value=val_text)
        self.invalidate_catalog_cache()
        serializer = AttributeGroupListSerializer(group)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], url_path='values')
    def add_value(self, request, pk=None):
        """Thêm một giá trị mới vào nhóm thuộc tính."""
        group = self.get_object()
        val_name = str(request.data.get('name_value') or request.data.get('name') or '').strip()
        if not val_name:
            return Response({'err_msg': 'Tên giá trị không được để trống.'}, status=status.HTTP_400_BAD_REQUEST)
        if AttributeValue.objects.filter(attribute_group=group, name_value__iexact=val_name).exists():
            return Response({'err_msg': f'Giá trị "{val_name}" đã tồn tại trong nhóm.'}, status=status.HTTP_409_CONFLICT)

        val = AttributeValue.objects.create(attribute_group=group, name_value=val_name)
        self.invalidate_catalog_cache()
        from syllabuses.serializer import AttributeValueBasicSerializer
        return Response(AttributeValueBasicSerializer(val).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['patch', 'delete'], url_path=r'values/(?P<val_id>\d+)')
    def manage_value(self, request, pk=None, val_id=None):
        """Đổi tên hoặc xóa một giá trị thuộc nhóm thuộc tính."""
        group = self.get_object()
        val = AttributeValue.objects.filter(attribute_group=group, id=val_id).first()
        if not val:
            return Response({'err_msg': 'Giá trị không tồn tại trong nhóm này.'}, status=status.HTTP_404_NOT_FOUND)

        if request.method == 'DELETE':
            val.delete()
            self.invalidate_catalog_cache()
            return Response(status=status.HTTP_204_NO_CONTENT)

        new_name = str(request.data.get('name_value') or request.data.get('name') or '').strip()
        if not new_name:
            return Response({'err_msg': 'Tên giá trị không được để trống.'}, status=status.HTTP_400_BAD_REQUEST)
        val.name_value = new_name
        val.save(update_fields=['name_value'])
        self.invalidate_catalog_cache()
        from syllabuses.serializer import AttributeValueBasicSerializer
        return Response(AttributeValueBasicSerializer(val).data, status=status.HTTP_200_OK)


class TypeRequirementView(CachedCatalogMixin, viewsets.ViewSet, generics.ListAPIView):
    queryset = TypeRequirement.objects.all()
    serializer_class = TypeRequirementSerializer
    permission_classes = [permissions.IsAuthenticated]
    cache_prefix = "catalog:type_requirements"
    cache_timeout = 1800


class ProgrammeLearningOutcomeView(CachedCatalogMixin, mixins.ListModelMixin,
               mixins.CreateModelMixin,
               mixins.UpdateModelMixin,
               mixins.DestroyModelMixin,
               viewsets.GenericViewSet):
    queryset = ProgrammeLearningOutcome.objects.all()
    serializer_class = ProgrammeLearningOutcomeSerializer
    pagination_class = ProgrammeLearningOutcomePagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = ProgrammeLearningOutcomeFilter
    http_method_names = ['get', 'post', 'patch', 'delete']
    cache_prefix = "catalog:plos"
    cache_timeout = 600

    def get_permissions(self):
        """Yêu cầu quyền Admin khi thay đổi PLO, còn lại chỉ cần đăng nhập."""
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [perms.IsAdmin()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        """Trả về danh sách PLO sắp xếp tự nhiên theo độ dài và tên."""
        return ProgrammeLearningOutcome.objects.annotate(
            name_len=Length('name')
        ).order_by('name_len', 'name')


class LearningMaterialsView(viewsets.ViewSet, generics.ListAPIView):
    queryset = LearningMaterial.objects.all()
    serializer_class = LearningMaterialSerializer
    pagination_class = LearningMaterialsPagination
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_class = LearningMaterialsFilter


class TypeLearningMaterialsView(CachedCatalogMixin, viewsets.ViewSet, generics.ListAPIView):
    queryset = TypeLearningMaterial.objects.all()
    serializer_class = TypeRequirementSerializer
    permission_classes = [permissions.IsAuthenticated]
    cache_prefix = "catalog:type_materials"
    cache_timeout = 1800


class ScheduleView(CachedCatalogMixin, viewsets.ViewSet, generics.ListAPIView, generics.CreateAPIView):
    queryset = ScheduleGroup.objects.all()
    serializer_class = ScheduleGroupSerializer
    permission_classes = [permissions.IsAuthenticated]
    cache_prefix = "catalog:schedule_groups"
    cache_timeout = 900
