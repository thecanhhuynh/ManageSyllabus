from django.db import transaction
from django.db.models import Q
from django.db.models.functions import Length
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import (
    permissions,
    status,
    viewsets,
)
from rest_framework.decorators import action
from rest_framework.response import Response
from syllabuses.core import perms
from syllabuses.core.filters import (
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
    SelectionSubSection,
    Subject,
    Syllabus,
    TemplateBlock,
    TemplateSelectionSubSection,
    TrainingProgram,
    TypeAssessment,
    TypeLearningMaterial,
    TypeRequirement,
)
from syllabuses.core.paginators import (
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
    TypeAssessmentSerializer,
    TypeRequirementSerializer,
)

from services.cache.cache_service import CachedCatalogMixin
from syllabuses.views.base_viewsets import (
    CatalogCrudViewSet,
    ListOnlyViewSet,
    SimpleNamedCatalogViewSet,
)

class FacultyView(CatalogCrudViewSet):
    queryset = Faculty.objects.all().order_by('id')
    serializer_class = FacultySerializer
    pagination_class = FacultyPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = FacultyFilter

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [perms.IsAdmin()]
        return [permissions.IsAuthenticated()]


class SubjectView(CatalogCrudViewSet):
    queryset = Subject.objects.select_related('credit').all().order_by('id')
    serializer_class = SubjectSerializer
    pagination_class = SubjectsPagination

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [perms.IsAdmin()]
        return [permissions.IsAuthenticated()]
    filter_backends = [DjangoFilterBackend]
    filterset_class = SubjectFilter


class MajorView(CatalogCrudViewSet):
    queryset = Major.objects.select_related('faculty').all().order_by('id')
    serializer_class = MajorSerializer
    pagination_class = MajorPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = MajorFilter
    permission_classes = [perms.IsAdmin]


class TrainingProgramView(CatalogCrudViewSet):
    queryset = TrainingProgram.objects.select_related('major__faculty').all().order_by('id')
    serializer_class = TrainingProgramSerializer
    pagination_class = TrainingPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = TrainingProgramFilter

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [perms.IsAdmin()]
        return [permissions.IsAuthenticated()]

    @action(detail=True, methods=['get'], url_path="syllabuses")
    def get_program_syllabuses(self, request, pk=None):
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
        if self.action in ['list', 'retrieve']:
            return [permissions.IsAuthenticated()]
        return [(perms.IsAdmin | perms.IsSpecialist)()]

    @staticmethod
    def _extract_initial_values(raw_values):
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
        name = " ".join(str(request.data.get('name') or '').split())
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

    def update(self, request, *args, **kwargs):
        group = self.get_object()
        name = " ".join(str(request.data.get('name') or '').split())
        if not name:
            return Response({'err_msg': 'Tên nhóm danh mục không được để trống.'}, status=status.HTTP_400_BAD_REQUEST)
        if AttributeGroup.objects.filter(name__iexact=name).exclude(pk=group.pk).exists():
            return Response({'err_msg': f'Nhóm danh mục "{name}" đã tồn tại.'}, status=status.HTTP_409_CONFLICT)
        group.name = name
        group.save(update_fields=['name'])
        self.invalidate_catalog_cache()
        return Response(AttributeGroupListSerializer(group).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='values')
    def add_value(self, request, pk=None):
        group = self.get_object()
        val_name = " ".join(str(request.data.get('name_value') or request.data.get('name') or '').split())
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
        group = self.get_object()
        val = AttributeValue.objects.filter(attribute_group=group, id=val_id).first()
        if not val:
            return Response({'err_msg': 'Giá trị không tồn tại trong nhóm này.'}, status=status.HTTP_404_NOT_FOUND)

        if request.method == 'DELETE':
            val.delete()
            self.invalidate_catalog_cache()
            return Response(status=status.HTTP_204_NO_CONTENT)

        new_name = " ".join(str(request.data.get('name_value') or request.data.get('name') or '').split())
        if not new_name:
            return Response({'err_msg': 'Tên giá trị không được để trống.'}, status=status.HTTP_400_BAD_REQUEST)
        if AttributeValue.objects.filter(attribute_group=group, name_value__iexact=new_name).exclude(pk=val.pk).exists():
            return Response({'err_msg': f'Giá trị "{new_name}" đã tồn tại trong nhóm.'}, status=status.HTTP_409_CONFLICT)
        val.name_value = new_name
        val.save(update_fields=['name_value'])
        self.invalidate_catalog_cache()
        from syllabuses.serializer import AttributeValueBasicSerializer
        return Response(AttributeValueBasicSerializer(val).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['get'], url_path='usage')
    def usage(self, request, pk=None):
        group = self.get_object()
        tpl_subs = TemplateSelectionSubSection.objects.filter(
            attribute_group_id=group.id
        ).select_related('main_section__template')
        template_names = sorted({
            s.main_section.template.name
            for s in tpl_subs
            if s.main_section_id and s.main_section.template_id
        })
        syllabus_count = (
            SelectionSubSection.objects.filter(attribute_group_id=group.id)
            .values('main_section__syllabus_id')
            .distinct()
            .count()
        )
        return Response({
            'template_count': len(template_names),
            'template_names': template_names,
            'template_subsection_count': tpl_subs.count(),
            'syllabus_count': syllabus_count,
        })

    def destroy(self, request, *args, **kwargs):
        group = self.get_object()
        with transaction.atomic():
            tpl_subs = list(
                TemplateSelectionSubSection.objects.filter(
                    attribute_group_id=group.id
                ).select_related('main_section')
            )
            sub_ids = [s.id for s in tpl_subs]
            affected_template_ids = {
                s.main_section.template_id for s in tpl_subs if s.main_section_id
            }
            if sub_ids:
                TemplateBlock.objects.filter(
                    sub_section_id__in=sub_ids, is_active=True
                ).update(is_active=False)
                TemplateSelectionSubSection.objects.filter(id__in=sub_ids).delete()
            TemplateBlock.objects.filter(
                block_type='selection',
                is_active=True,
                config__attribute_group_id=group.id,
            ).update(is_active=False)
            group.delete()

        self.invalidate_catalog_cache()
        from services.cache.syllabus_cache_service import SyllabusCacheService
        for tpl_id in affected_template_ids:
            SyllabusCacheService.invalidate_template(tpl_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class TypeRequirementView(SimpleNamedCatalogViewSet):
    queryset = TypeRequirement.objects.all().order_by('id')
    serializer_class = TypeRequirementSerializer
    cache_prefix = "catalog:type_requirements"
    cache_timeout = 1800
    entity_label = "loại môn điều kiện"
    usage_relation = "requirement_subjects"
    usage_unit_label = "môn học điều kiện"
    max_name_length = 30


class TypeAssessmentView(SimpleNamedCatalogViewSet):
    queryset = TypeAssessment.objects.all().order_by('id')
    serializer_class = TypeAssessmentSerializer
    cache_prefix = "catalog:type_assessments"
    cache_timeout = 1800
    entity_label = "loại đánh giá"
    usage_relation = "assessments__syllabus_id"
    usage_unit_label = "đề cương"


class ProgrammeLearningOutcomeView(CachedCatalogMixin, CatalogCrudViewSet):
    queryset = ProgrammeLearningOutcome.objects.all()
    serializer_class = ProgrammeLearningOutcomeSerializer
    pagination_class = ProgrammeLearningOutcomePagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = ProgrammeLearningOutcomeFilter
    cache_prefix = "catalog:plos"
    cache_timeout = 600

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [perms.IsAdmin()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        return ProgrammeLearningOutcome.objects.annotate(
            name_len=Length('name')
        ).order_by('name_len', 'name')


class LearningMaterialsView(ListOnlyViewSet):
    queryset = LearningMaterial.objects.all().order_by('id')
    serializer_class = LearningMaterialSerializer
    pagination_class = LearningMaterialsPagination
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_class = LearningMaterialsFilter


class TypeLearningMaterialsView(SimpleNamedCatalogViewSet):
    queryset = TypeLearningMaterial.objects.all().order_by('id')
    serializer_class = TypeRequirementSerializer
    cache_prefix = "catalog:type_materials"
    cache_timeout = 1800
    entity_label = "loại học liệu"
    usage_relation = "syllabuslearningmaterial__syllabus_id"
    usage_unit_label = "đề cương"


class ScheduleView(SimpleNamedCatalogViewSet):
    queryset = ScheduleGroup.objects.all().order_by('id')
    serializer_class = ScheduleGroupSerializer
    cache_prefix = "catalog:schedule_groups"
    cache_timeout = 900
    entity_label = "lớp học"
    usage_relation = "teaching_sessions__syllabus_id"
    usage_unit_label = "đề cương"
    allow_authenticated_create = True
