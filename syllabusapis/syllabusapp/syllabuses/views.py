import copy
import logging
import os
import time

from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from oauth2_provider.views import TokenView

logger = logging.getLogger(__name__)
from datetime import datetime
import io

import redis
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.http import HttpResponse, StreamingHttpResponse, JsonResponse
from django.utils import timezone

from django.db.models import Q
from django.db.models.functions import Length
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets, status, generics, parsers, permissions, mixins
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from handlers.docx_cleaner import DocxCleanerService
from handlers.renderer import MasterTemplateRenderer, SyllabusDocxRenderer
from handlers.block_style_renderer import BlockStyleDocxRenderer
from handlers.shell_renderer import ShellDocxRenderer
from syllabuses.throttles import (
    AuthIntervalThrottle,
    BulkBroadcastIntervalThrottle,
    DocxExportIntervalThrottle,
    PreviewInlineGreedyThrottle,
    ReadGreedyThrottle,
    WriteGreedyThrottle,
)
from services.notify_service import NotifyService
from services.template import (
    TemplateBulkSpacingService,
    TemplateCloneService,
    TemplateHeaderFooterService,
)
from services.user_service import UserService
from syllabuses import perms
from syllabuses.filters import (
    FacultyFilter,
    LearningMaterialsFilter,
    LecturerFilter,
    MajorFilter,
    ProgrammeLearningOutcomeFilter,
    SubjectFilter,
    SyllabusFilter,
    TemplateFilter,
    TrainingProgramFilter,
    UserFilter,
)
from syllabuses.models import User, Syllabus, Faculty, Subject, AttributeGroup, AttributeValue, TypeRequirement, \
    ProgrammeLearningOutcome, LearningMaterial, TypeLearningMaterial, CourseLearningOutcome, Assessment, \
    ScheduleGroup, Major, TrainingProgram, Lecturer, TemplateSyllabus, TemplateMainSection, \
    TemplateBlock, CustomColumn, CustomColumnValue, Notification, generate_custom_column_key
from syllabuses.paginators import UserPaginator, SyllabusPagination, FacultyPagination, SubjectsPagination, \
    LearningMaterialsPagination, MajorPagination, TrainingPagination, ProgrammeLearningOutcomePagination, \
    LecturerPagination, TemplatePagination, NotificationPagination
from syllabuses.serializer import UserSerializer, UserDetailSerializer, SyllabusSerializer, FacultySerializer, \
    SubjectSerializer, SyllabusDetailSerializer, AttributeGroupListSerializer, TypeRequirementSerializer, \
    ProgrammeLearningOutcomeSerializer, LearningMaterialSerializer, ScheduleGroupSerializer, \
    MajorSerializer, TrainingProgramSerializer, SyllabusBasicSerializer, LecturerBasicSerializer, \
    TemplateSyllabusSerializer, TemplateSyllabusBasicSerializer, \
    TemplateBlockSerializer, CustomColumnSerializer, CustomColumnValueSerializer, NotificationSerializer
from syllabuses.strategies import SUB_SECTION_STRATEGIES, DefaultStrategy

logger = logging.getLogger(__name__)

class UserView(mixins.ListModelMixin,
               mixins.RetrieveModelMixin,
               mixins.CreateModelMixin,
               mixins.UpdateModelMixin,
               mixins.DestroyModelMixin,
               viewsets.GenericViewSet):
    queryset = User.objects.all()
    pagination_class = UserPaginator
    parser_classes = [parsers.MultiPartParser, parsers.JSONParser]
    filter_backends = [DjangoFilterBackend]
    filterset_class = UserFilter
    http_method_names = ['get', 'post', 'patch', 'put', 'delete']

    def get_queryset(self):
        """Trả về danh sách người dùng theo vai trò của tài khoản hiện tại."""
        base_query = User.objects.select_related(
            'lecturer_profile', 'lecturer_profile__faculty'
        ).order_by('-id')

        user = self.request.user
        if not user or not user.is_authenticated:
            return base_query.filter(is_active=True)

        if getattr(user, 'user_role', None) == 'admin' or user.is_superuser:
            return base_query

        return base_query.filter(is_active=True)

    def get_serializer_class(self):
        """Chọn serializer tương ứng cho tạo mới hoặc xem/cập nhật người dùng."""
        if self.action == 'create':
            return UserSerializer
        return UserDetailSerializer

    def get_permissions(self):
        """Áp dụng phân quyền đăng nhập cho thao tác cá nhân và Admin cho quản trị."""
        if self.action in ['current_user', 'user_signature', 'change_password']:
            return [permissions.IsAuthenticated()]
        return [perms.IsAdmin()]

    def update(self, request, *args, **kwargs):
        """Cập nhật thông tin tài khoản người dùng và ghi log nếu lỗi validation."""
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        if not serializer.is_valid():
            logging.getLogger(__name__).error(
                "Lỗi validation UserView (User ID: %s): %s | Payload: %s",
                instance.id, serializer.errors, request.data
            )
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        self.perform_update(serializer)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=False, methods=['get', 'post', 'delete'], url_path='signature',
            permission_classes=[permissions.IsAuthenticated])
    def user_signature(self, request):
        """Xem, tải lên hoặc xóa ảnh chữ ký cá nhân của người dùng hiện tại."""
        lecturer = getattr(request.user, 'lecturer_profile', None)
        if not lecturer:
            lecturer, _ = Lecturer.objects.get_or_create(user=request.user)

        if request.method == 'GET':
            sig_url = self._build_absolute_sig_url(request, lecturer)
            return Response({'signature_url': sig_url, 'faculty_role': lecturer.faculty_role})

        if request.method == 'DELETE':
            if lecturer.signature_image:
                lecturer.signature_image.delete(save=False)
                lecturer.signature_image = None
                lecturer.save(update_fields=['signature_image'])
            return Response({'signature_url': None}, status=status.HTTP_200_OK)

        image_data = request.data.get('signature_image') or request.FILES.get('signature_image')
        from services.signature_service import SignatureService
        resolved = SignatureService.process_signature_image(image_data)
        if not resolved:
            return Response({'error': 'Dữ liệu chữ ký không hợp lệ.'}, status=status.HTTP_400_BAD_REQUEST)

        if lecturer.signature_image:
            lecturer.signature_image.delete(save=False)
        lecturer.signature_image = resolved
        lecturer.save(update_fields=['signature_image'])
        sig_url = self._build_absolute_sig_url(request, lecturer)
        return Response({'signature_url': sig_url}, status=status.HTTP_200_OK)

    def _build_absolute_sig_url(self, request, lecturer) -> str | None:
        """Tạo URL tuyệt đối cho ảnh chữ ký cá nhân của giảng viên."""
        if not lecturer or not lecturer.signature_image:
            return None
        try:
            return request.build_absolute_uri(lecturer.signature_image.url)
        except Exception:
            return lecturer.signature_image.url

    def partial_update(self, request, *args, **kwargs):
        """Cập nhật một phần thông tin tài khoản người dùng."""
        kwargs['partial'] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        """Vô hiệu hóa tài khoản người dùng thay vì xóa cứng."""
        instance = self.get_object()
        if instance.id == request.user.id:
            return Response(
                {"error": "Admin không thể tự vô hiệu hóa tài khoản của chính mình."},
                status=status.HTTP_400_BAD_REQUEST
            )

        instance.is_active = False
        instance.active = False
        instance.save(update_fields=['is_active', 'active'])
        return Response(
            {"message": "Vô hiệu hóa tài khoản thành công."},
            status=status.HTTP_200_OK
        )

    @action(detail=True, methods=['post'], url_path='activate', permission_classes=[perms.IsAdmin])
    def activate(self, request, pk=None):
        """Kích hoạt lại tài khoản người dùng đã bị vô hiệu hóa."""
        instance = self.get_object()
        instance.is_active = True
        instance.active = True
        instance.save(update_fields=['is_active', 'active'])
        return Response(
            {"message": "Kích hoạt tài khoản thành công."},
            status=status.HTTP_200_OK
        )

    @action(detail=False, methods=['get', 'patch'], url_path='current-user',
            permission_classes=[permissions.IsAuthenticated])
    def current_user(self, request):
        """Lấy hoặc cập nhật thông tin cá nhân của người dùng đang đăng nhập."""
        u = request.user
        if request.method == 'PATCH':
            serializer = self.get_serializer(u, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        serializer = self.get_serializer(u)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=False, methods=['post'], url_path='change-password',
            permission_classes=[permissions.IsAuthenticated])
    def change_password(self, request):
        """Xác thực mật khẩu cũ và đổi mật khẩu cho người dùng hiện tại."""
        user = request.user
        old_password = request.data.get('old_password')
        new_password = request.data.get('new_password')

        if not old_password or not new_password:
            return Response(
                {"error": "Vui lòng cung cấp mật khẩu cũ và mật khẩu mới."},
                status=status.HTTP_400_BAD_REQUEST
            )
        if not user.check_password(old_password):
            return Response(
                {"error": "Mật khẩu hiện tại không chính xác."},
                status=status.HTTP_400_BAD_REQUEST
            )
        if old_password == new_password:
            return Response(
                {"error": "Mật khẩu mới không được trùng với mật khẩu hiện tại."},
                status=status.HTTP_400_BAD_REQUEST
            )

        from django.contrib.auth.password_validation import validate_password
        try:
            validate_password(new_password, user=user)
        except Exception as e:
            msg = list(e.messages)[0] if hasattr(e, 'messages') and e.messages else str(e)
            return Response({"error": msg}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(new_password)
        user.save()
        return Response({"message": "Đổi mật khẩu thành công."}, status=status.HTTP_200_OK)



class LecturerView(viewsets.ReadOnlyModelViewSet):
    queryset = Lecturer.objects.select_related('user', 'faculty').filter(user__is_active=True)
    serializer_class = LecturerBasicSerializer
    pagination_class = LecturerPagination
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_class = LecturerFilter

class SyllabusView(viewsets.ModelViewSet):
    throttle_classes = [ReadGreedyThrottle, WriteGreedyThrottle]
    queryset = Syllabus.objects.select_related(
        'subject', 'faculty', 'lecturer__user', 'approved_by'
    ).prefetch_related('training_programs').all().order_by("-created_date")
    pagination_class = SyllabusPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = SyllabusFilter
    def get_serializer_class(self):
        """Chọn serializer chi tiết khi xem/sửa và cơ bản khi liệt kê/tạo."""
        if self.action in ['retrieve', 'update', 'partial_update']:
            return SyllabusDetailSerializer
        return SyllabusSerializer

    def get_permissions(self):
        """Phân quyền thao tác đề cương theo hành động và vai trò."""
        if self.action == 'create':
            return [perms.IsAdmin()]
        if self.action == 'bulk_update_deadlines':
            return [(perms.IsAdmin | perms.IsSpecialist)()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        """Lọc danh sách đề cương theo quyền truy cập của người dùng."""
        query = self.queryset
        user = self.request.user
        if not user.is_authenticated:
            return query.none()
        if user.is_superuser or getattr(user, 'user_role', None) in ['admin', 'specialist']:
            return query
        lecturer = getattr(user, 'lecturer_profile', None)
        if lecturer and lecturer.is_leader and lecturer.faculty_id:
            return query.filter(Q(lecturer__user=user) | Q(faculty_id=lecturer.faculty_id))
        return query.filter(lecturer__user=user)

    def perform_update(self, serializer):
        """Kiểm tra trạng thái duyệt, hạn biên soạn và lưu lịch sử chỉnh sửa."""
        instance = serializer.instance
        if instance and instance.is_approved:
            from rest_framework.exceptions import ValidationError
            raise ValidationError(
                {"err_msg": "Đề cương đã được phê duyệt. Vui lòng liên hệ Lãnh đạo Khoa hủy duyệt trước khi chỉnh sửa."}
            )

        start_dt = serializer.validated_data.get('start_date_edition')
        end_dt = serializer.validated_data.get('end_date_edition')
        if start_dt and end_dt and (end_dt - start_dt).total_seconds() < 3 * 86400:
            from rest_framework.exceptions import ValidationError
            raise ValidationError(
                {"err_msg": "Thời hạn kết thúc phải cách thời gian bắt đầu tối thiểu 3 ngày theo quy định BR-03."}
            )

        user = self.request.user
        time_str = timezone.localtime().strftime('%H:%M %d/%m/%Y')
        edit_msg = f"{user.last_name} {user.first_name} đã chỉnh sửa lúc {time_str}"
        serializer.save(edit_date=edit_msg)

    @action(detail=False, methods=['patch'], url_path='bulk-update-deadlines')
    def bulk_update_deadlines(self, request):
        """Cập nhật hàng loạt thời hạn biên soạn cho danh sách đề cương."""
        ids = request.data.get('ids', [])
        start_date = request.data.get('start_date')
        end_date = request.data.get('end_date')
        if not ids:
            return Response({"err_msg": "Thiếu dữ liệu."}, status=status.HTTP_400_BAD_REQUEST)
        if not start_date:
            return Response({"err_msg": "Thiếu ngày bắt đầu."}, status=status.HTTP_400_BAD_REQUEST)
        if not end_date:
            return Response({'err_msg': 'Thiếu ngày kết thúc.'}, status=status.HTTP_400_BAD_REQUEST)
        if str(start_date) >= str(end_date):
            return Response({'err_msg': 'Ngày kết thúc phải sau ngày bắt đầu.'}, status=status.HTTP_400_BAD_REQUEST)

        from datetime import datetime
        try:
            s_dt = datetime.fromisoformat(str(start_date).replace('Z', '+00:00'))
            e_dt = datetime.fromisoformat(str(end_date).replace('Z', '+00:00'))
            if (e_dt - s_dt).total_seconds() < 3 * 86400:
                return Response(
                    {"err_msg": "Thời hạn kết thúc phải cách thời gian bắt đầu tối thiểu 3 ngày theo quy định BR-03."},
                    status=status.HTTP_400_BAD_REQUEST
                )
        except (ValueError, TypeError):
            pass

        user = self.request.user
        time_str = timezone.localtime().strftime('%H:%M %d/%m/%Y')

        msg = f"{user.last_name} {user.first_name} đã phân công deadline lúc {time_str}"
        Syllabus.objects.filter(id__in=ids).update(start_date_edition=start_date, end_date_edition=end_date,
                                                   edit_date=msg)
        return Response({"msg": f"Đã cập nhật {len(ids)} đề cương."}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['get'], url_path='clos')
    def get_clos(self, request, pk=None):
        """Trả về danh sách chuẩn đầu ra môn học (CLO) của đề cương."""
        syllabus = self.get_object()
        clos = CourseLearningOutcome.objects.filter(course_objective__syllabus=syllabus)

        data = [{
            "id": clo.id,
            "name": f"CLO{clo.course_objective.position}.{clo.position}" if hasattr(clo,
                                                                                    'position') else f"CLO {clo.id}",
            "content": clo.content
        } for clo in clos]

        return Response(data)

    @action(detail=True, methods=['get'], url_path='assessments')
    def get_assessments(self, request, pk=None):
        """Trả về danh sách loại hình đánh giá của đề cương."""
        syllabus = self.get_object()
        assessments = Assessment.objects.filter(syllabus=syllabus).select_related('type_assessment')
        data = [{
            "id": assessment.id,
            "name": assessment.type_assessment.name
        } for assessment in assessments]

        return Response(data)

    @action(detail=True, methods=['get'], url_path='learning-materials')
    def get_learning_materials(self, request, pk=None):
        """Trả về danh sách tài liệu học tập của đề cương."""
        syllabus = self.get_object()
        learning_materials = LearningMaterial.objects.filter(syllabuses_rel=syllabus)
        data = [{
            "id": learning_material.id,
            "name": learning_material.name
        }for learning_material in learning_materials]
        return Response(data)

    @action(detail=True, methods=['get', 'post', 'put'], url_path='custom-values')
    def custom_values(self, request, pk=None):
        """Lấy hoặc lưu giá trị các cột tùy biến cho đề cương."""
        syllabus = self.get_object()
        template = getattr(syllabus, 'template', None)
        if not template:
            return Response([])

        if request.method == 'GET':
            qs = CustomColumnValue.objects.filter(column__template=template)
            table_code = request.query_params.get('table_code')
            object_id = request.query_params.get('object_id')
            if table_code:
                qs = qs.filter(column__table_code=table_code)
            if object_id:
                qs = qs.filter(object_id=str(object_id))
            return Response(CustomColumnValueSerializer(qs, many=True).data)

        items = request.data.get('values')
        if items is None and isinstance(request.data, list):
            items = request.data
        elif items is None and isinstance(request.data, dict):
            items = [request.data]

        saved = []
        for item in (items or []):
            col_id = item.get('column') or item.get('column_id')
            col_key = item.get('column_key')
            obj_id = item.get('object_id')
            val = item.get('value', '')

            col = None
            if col_id:
                col = CustomColumn.objects.filter(id=col_id, template=template).first()
            elif col_key:
                col = CustomColumn.objects.filter(column_key=col_key, template=template).first()

            if col and obj_id:
                obj, _ = CustomColumnValue.objects.update_or_create(
                    column=col,
                    object_id=str(obj_id),
                    defaults={'value': str(val)},
                )
                saved.append(obj)

        return Response({
            'message': f'Đã lưu {len(saved)} giá trị tùy biến.',
            'values': CustomColumnValueSerializer(saved, many=True).data,
        }, status=status.HTTP_200_OK)

    @action(detail=True, methods=['get'], url_path='signatures',
            permission_classes=[permissions.IsAuthenticated])
    def get_signatures(self, request, pk=None):
        """Lấy danh sách chữ ký số trên đề cương theo thời gian ký."""
        syllabus = self.get_object()
        from syllabuses.serializer import SyllabusSignatureSerializer
        sigs = syllabus.signatures.order_by('signed_at')
        return Response(SyllabusSignatureSerializer(sigs, many=True).data)

    @action(detail=True, methods=['get'], url_path='validation-status',
            permission_classes=[permissions.IsAuthenticated])
    def validation_status(self, request, pk=None):
        """Kiểm tra mức độ hoàn thiện nội dung của đề cương trước khi ký."""
        syllabus = self.get_object()
        from services.signature_service import SignatureService
        is_complete, missing_items = SignatureService.validate_syllabus_completeness(syllabus)
        return Response({
            "is_complete": is_complete,
            "missing_items": missing_items,
        }, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='sign',
            permission_classes=[permissions.IsAuthenticated])
    def sign_syllabus(self, request, pk=None):
        """Thực hiện ký số xác nhận đề cương theo vai trò người ký."""
        syllabus = self.get_object()
        role = request.data.get('role')
        image_data = request.data.get('signature_image') or request.FILES.get('signature_image')
        title = request.data.get('title')

        from services.signature_service import SignatureService
        sig, err = SignatureService.sign_syllabus(
            user=request.user,
            syllabus=syllabus,
            role=role,
            image_raw=image_data,
            title=title,
        )
        if not sig:
            return Response({'error': err}, status=status.HTTP_400_BAD_REQUEST)

        from syllabuses.serializer import SyllabusSignatureSerializer
        return Response(SyllabusSignatureSerializer(sig).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='approve',
            permission_classes=[permissions.IsAuthenticated])
    def approve_syllabus(self, request, pk=None):
        """Kiểm tra điều kiện hợp lệ và phê duyệt đề cương."""
        syllabus = self.get_object()
        if not self._can_approve_syllabus(request.user, syllabus):
            return Response(
                {"error": "Chỉ Lãnh đạo Khoa phụ trách hoặc Quản trị viên mới có quyền phê duyệt đề cương."},
                status=status.HTTP_403_FORBIDDEN
            )

        is_admin = request.user.is_superuser or getattr(request.user, 'user_role', None) in ['admin', 'specialist']
        if not is_admin and syllabus.lecturer and syllabus.lecturer.user_id == request.user.id:
            return Response(
                {"error": "Bạn là giảng viên biên soạn đề cương này nên không thể tự phê duyệt theo quy định BR-04. Vui lòng chuyển cho Lãnh đạo khác của Khoa phê duyệt."},
                status=status.HTTP_400_BAD_REQUEST
            )

        from syllabuses.models import TeachingSession, Assessment, Method, SyllabusSignature
        if not TeachingSession.objects.filter(syllabus=syllabus).exists():
            return Response(
                {"error": "Đề cương chưa có Kế hoạch giảng dạy. Không thể phê duyệt."},
                status=status.HTTP_400_BAD_REQUEST
            )
        if not Assessment.objects.filter(syllabus=syllabus).exists():
            return Response(
                {"error": "Đề cương chưa có Phương pháp đánh giá. Không thể phê duyệt."},
                status=status.HTTP_400_BAD_REQUEST
            )

        methods = Method.objects.filter(assessment__syllabus=syllabus)
        total_weight = sum(m.weight for m in methods if m.weight is not None)
        if not methods.exists() or total_weight != 100:
            return Response(
                {"error": f"Tổng trọng số các phương pháp đánh giá phải bằng đúng 100% theo quy định BR-02 (hiện tại: {total_weight}%). Không thể phê duyệt."},
                status=status.HTTP_400_BAD_REQUEST
            )

        has_lec_sig = SyllabusSignature.objects.filter(
            syllabus=syllabus,
            role=SyllabusSignature.SignatureRole.LECTURER,
            status=SyllabusSignature.SignatureStatus.SIGNED,
        ).exists()
        if not has_lec_sig:
            return Response(
                {"error": "Giảng viên biên soạn chưa ký số xác nhận đề cương. Vui lòng yêu cầu giảng viên ký số trước khi phê duyệt."},
                status=status.HTTP_400_BAD_REQUEST
            )

        syllabus.status = Syllabus.Status.APPROVED
        syllabus.approved_by = request.user
        syllabus.approved_date = timezone.now()
        syllabus.save(update_fields=['status', 'approved_by', 'approved_date'])
        NotifyService.notify_lecturer_syllabus(
            syllabus,
            f'Đề cương "{syllabus.name}" đã được phê duyệt.',
        )
        return Response({
            "message": "Phê duyệt đề cương thành công.",
            "status": syllabus.status,
            "approved_by": request.user.get_full_name() or request.user.username,
            "approved_date": syllabus.approved_date.strftime("%d/%m/%Y %H:%M")
        }, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='unapprove',
            permission_classes=[permissions.IsAuthenticated])
    def unapprove_syllabus(self, request, pk=None):
        """Hủy phê duyệt đề cương, chuyển về Bản nháp và thông báo giảng viên."""
        syllabus = self.get_object()
        if not self._can_approve_syllabus(request.user, syllabus):
            return Response(
                {"error": "Chỉ Lãnh đạo Khoa phụ trách hoặc Quản trị viên mới có quyền hủy phê duyệt đề cương."},
                status=status.HTTP_403_FORBIDDEN
            )
        reason = str(request.data.get('reason') or '').strip()
        syllabus.status = Syllabus.Status.DRAFT
        syllabus.approved_by = None
        syllabus.approved_date = None
        syllabus.save(update_fields=['status', 'approved_by', 'approved_date'])

        from syllabuses.models import SyllabusSignature
        SyllabusSignature.objects.filter(
            syllabus=syllabus,
            role=SyllabusSignature.SignatureRole.FACULTY_DEAN
        ).update(
            status=SyllabusSignature.SignatureStatus.REJECTED,
            comments=reason if reason else "Lãnh đạo Khoa yêu cầu chỉnh sửa lại nội dung."
        )
        reason_suffix = f": {reason}" if reason else ""
        NotifyService.notify_lecturer_syllabus(
            syllabus,
            f'Đề cương "{syllabus.name}" bị hủy phê duyệt{reason_suffix}.',
        )

        return Response({
            "message": "Đã hủy phê duyệt, đề cương đã chuyển về trạng thái Bản nháp.",
            "status": syllabus.status,
            "reason": reason
        }, status=status.HTTP_200_OK)

    def _can_approve_syllabus(self, user, syllabus) -> bool:
        """Kiểm tra người dùng có quyền duyệt hoặc hủy duyệt đề cương."""
        if user.is_superuser or getattr(user, 'user_role', None) in ['admin', 'specialist']:
            return True
        lecturer = getattr(user, 'lecturer_profile', None)
        if not lecturer or not lecturer.is_leader:
            return False
        if not syllabus.faculty_id or lecturer.faculty_id != syllabus.faculty_id:
            return False
        return True


from handlers.block_style_validator import (
    get_default_block_layout as _default_block_layout,
    validate_block_layout as _validate_block_layout,
)

class TemplateSyllabusView(viewsets.ModelViewSet):
    throttle_classes = [ReadGreedyThrottle, WriteGreedyThrottle]
    queryset = TemplateSyllabus.objects.prefetch_related('main_sections__sub_sections').all()
    permission_classes = [perms.IsSpecialist | perms.IsAdmin]
    pagination_class = TemplatePagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = TemplateFilter

    def get_serializer_class(self):
        """Chọn serializer chi tiết khi xem/sửa và cơ bản khi liệt kê."""
        if self.action in ['retrieve', 'update', 'partial_update']:
            return TemplateSyllabusSerializer
        return TemplateSyllabusBasicSerializer

    def get_permissions(self):
        """Cho phép đăng nhập xem cột tùy biến, thao tác khác cần quyền quản trị."""
        if self.action == 'custom_columns' and self.request.method == 'GET':
            return [permissions.IsAuthenticated()]
        return [(perms.IsSpecialist | perms.IsAdmin)()]

    @action(detail=True, methods=['post'], url_path='clone', throttle_classes=[DocxExportIntervalThrottle])
    def clone_template(self, request, pk=None):
        """Nhân bản toàn bộ biểu mẫu gồm file, phần mục, cột tùy biến và block."""
        old_template = self.get_object()
        new_name = request.data.get("new_name", old_template.name)
        new_version = request.data.get("new_version", f"{old_template.version}_copy")
        try:
            new_template = TemplateCloneService.clone(old_template, new_name, new_version)
        except ValueError as err:
            return Response({"err_msg": str(err)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(new_template).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get'], url_path='control-fields')
    def get_control_fields(self, request, pk=None):
        """
        API trả về danh sách các token (thẻ) khả dụng để React render lên Sidebar.
        """
        registry = MasterTemplateRenderer.get_all_available_tags(template_id=pk)
        return Response(registry, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='upload-docx',
            parser_classes=[parsers.MultiPartParser])
    def upload_docx(self, request, pk=None):
        """
        Upload file DOCX gốc mới. Hệ thống tự động chạy DocxCleanerService
        (Chiến lược A) và lưu kết quả vào `file_clean`.

        Body (multipart): file=<DOCX file>
        """
        template = self.get_object()
        uploaded_file = request.FILES.get('file')

        if not uploaded_file:
            return Response(
                {'error': 'Vui lòng gửi kèm file DOCX.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        if not uploaded_file.name.endswith('.docx'):
            return Response(
                {'error': 'Chỉ chấp nhận file định dạng .docx'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if uploaded_file.size > 20 * 1024 * 1024:
            return Response(
                {'error': 'Dung lượng file vượt quá giới hạn tối đa cho phép (20MB).'},
                status=status.HTTP_400_BAD_REQUEST
            )

        file_bytes = uploaded_file.read()

        import zipfile
        try:
            with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
                if 'word/document.xml' not in zf.namelist():
                    return Response(
                        {'error': 'File DOCX không đúng cấu trúc OpenXML (thiếu word/document.xml).'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
        except zipfile.BadZipFile:
            return Response(
                {'error': 'Tệp tải lên không phải là file DOCX hợp lệ hoặc cấu trúc file zip bị hỏng.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        cleaned_buffer, report = DocxCleanerService.clean(file_bytes)

        old_file_name = template.file.name if template.file else None
        old_clean_name = template.file_clean.name if template.file_clean else None

        template.file.save(uploaded_file.name, ContentFile(file_bytes), save=False)
        template.file_clean.save(
            uploaded_file.name,
            ContentFile(cleaned_buffer.read()),
            save=False
        )
        template.save()

        self._delete_orphaned_template_file(old_file_name, template.file.name, template.id)
        self._delete_orphaned_template_file(old_clean_name, template.file_clean.name, template.id)

        return Response({
            'message': 'Upload và làm sạch thành công.',
            'clean_report': report.summary(),
        }, status=status.HTTP_200_OK)

    @staticmethod
    def _delete_orphaned_template_file(old_name: str | None, new_name: str | None, template_id: int) -> None:
        """Xóa file biểu mẫu cũ nếu không còn biểu mẫu nào khác sử dụng."""
        if not old_name or old_name == new_name:
            return
        in_use = TemplateSyllabus.objects.exclude(id=template_id).filter(
            Q(file=old_name) | Q(file_clean=old_name)
        ).exists()
        if in_use:
            return
        try:
            if default_storage.exists(old_name):
                default_storage.delete(old_name)
        except Exception:
            logger.exception("Failed to delete replaced template file")

    @action(detail=True, methods=['get', 'patch'], url_path='style-config')
    def style_config(self, request, pk=None):
        """
        GET:   Trả về block_layout hiện tại (hoặc default nếu chưa có).
        PATCH: Cập nhật block_layout draft, chưa publish (chưa gửi SSE).
        """
        template = self.get_object()

        if request.method == 'GET':
            return self._get_style_config(template)
        return self._patch_style_config(request, template)

    @staticmethod
    def _get_style_config(template):
        """Trả về block_layout hiện tại hoặc schema default nếu chưa có."""
        layout = template.block_layout or _default_block_layout()
        return Response({
            'template_name': template.name,
            'block_layout': layout,
            'layout_published_at': template.layout_published_at,
        }, status=status.HTTP_200_OK)

    @staticmethod
    def _patch_style_config(request, template):
        """Lưu draft block_layout và tùy chọn gửi notify/sync đến các đề cương."""
        block_layout = request.data.get('block_layout')
        if not isinstance(block_layout, dict):
            return Response(
                {'error': 'block_layout phải là JSON object.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        template.block_layout = block_layout
        template.save(update_fields=['block_layout'])

        should_notify = bool(request.data.get('notify'))
        should_sync = bool(request.data.get('sync_syllabuses'))
        if should_notify and template.is_active:
            NotifyService.notify_template_updated(
                template.id,
                template.name,
                label_overrides=(template.block_layout or {}).get('label_overrides', {}),
            )
            NotifyService.notify_template_lecturers(template, action_label='vừa được cập nhật')
        if should_sync and template.is_active:
            template.save()

        return Response({'message': 'Lưu draft thành công.'}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='publish-style', throttle_classes=[BulkBroadcastIntervalThrottle])
    def publish_style(self, request, pk=None):
        """
        Lưu block_layout chính thức vào DB + gửi SSE cho Lecturer.

        Body (JSON): { "block_layout": { ... } }
        """
        template = self.get_object()
        block_layout = request.data.get('block_layout')

        error = _validate_block_layout(block_layout)
        if error:
            return Response({'error': error}, status=status.HTTP_400_BAD_REQUEST)

        template.block_layout = block_layout
        template.layout_published_at = timezone.now()
        template.is_active = True
        template.save(update_fields=['block_layout', 'layout_published_at', 'is_active'])

        NotifyService.notify_template_updated(
            template.id, template.name,
            label_overrides=(template.block_layout or {}).get('label_overrides', {})
        )
        NotifyService.notify_template_lecturers(template, action_label='vừa được ban hành')

        return Response({
            'message': 'Publish thành công. Lecturer đã được thông báo.',
            'layout_published_at': template.layout_published_at,
        }, status=status.HTTP_200_OK)

    @action(detail=True, methods=['get', 'post'], url_path='blocks')
    def blocks(self, request, pk=None):
        """Lấy danh sách block đã đồng bộ, sắp xếp lại hoặc tạo block mới."""
        template = self.get_object()
        if request.method == 'GET':
            from services.template_block_sync_service import TemplateBlockSyncService
            items = TemplateBlockSyncService.sync_blocks_for_template(template)
            return Response(TemplateBlockSerializer(items, many=True).data)

        incoming = request.data
        if 'blocks' in incoming and isinstance(incoming['blocks'], list):
            for item in incoming['blocks']:
                b_id = item.get('id')
                pos = item.get('position')
                if b_id and pos is not None:
                    TemplateBlock.objects.filter(id=b_id, template=template).update(position=pos)
            return Response({'message': 'Cập nhật thứ tự thành công.'})

        data = dict(incoming)
        data['template'] = template.id
        serializer = TemplateBlockSerializer(data=data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save(template=template)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get', 'post'], url_path='custom-columns')
    def custom_columns(self, request, pk=None):
        """Lấy danh sách hoặc thêm mới cột tùy biến cho bảng của biểu mẫu."""
        template = self.get_object()
        if request.method == 'GET':
            qs = CustomColumn.objects.filter(template=template, is_active=True)
            table_code = request.query_params.get('table_code')
            if table_code:
                qs = qs.filter(table_code=table_code)
            return Response(CustomColumnSerializer(qs, many=True).data)

        table_code = request.data.get('table_code')
        if not table_code:
            return Response({'error': 'Thiếu table_code.'}, status=status.HTTP_400_BAD_REQUEST)

        current_count = CustomColumn.objects.filter(template=template, table_code=table_code, is_active=True).count()
        if current_count >= 10:
            return Response({'error': 'Mỗi bảng chỉ được tối đa 10 cột tùy biến.'}, status=status.HTTP_400_BAD_REQUEST)

        key = generate_custom_column_key(template.id, table_code)
        data = dict(request.data)
        data['template'] = template.id
        serializer = CustomColumnSerializer(data=data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save(template=template, column_key=key)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get', 'patch'], url_path='header-footer')
    def header_footer(self, request, pk=None):
        """Xem hoặc cập nhật cấu hình Header/Footer của biểu mẫu."""
        template = self.get_object()
        if request.method == 'GET':
            return Response(TemplateHeaderFooterService.get_config(template))

        hf_data = request.data.get('header_footer', request.data)
        saved_hf, err_msg = TemplateHeaderFooterService.update_config(template, hf_data)
        if err_msg:
            return Response({'error': err_msg}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'message': 'Cập nhật Header/Footer thành công.', 'header_footer': saved_hf})

    @action(
        detail=True,
        methods=['post'],
        url_path='upload-logo',
        parser_classes=[parsers.MultiPartParser, parsers.FormParser],
    )
    def upload_logo(self, request, pk=None):
        """Tải lên ảnh logo header mới và xóa logo cũ của biểu mẫu."""
        template = self.get_object()
        logo_url, err_msg = TemplateHeaderFooterService.upload_logo(template, request.FILES.get('logo'))
        if err_msg:
            return Response({'error': err_msg}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'logo_url': logo_url}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['delete'], url_path='delete-logo')
    def delete_logo(self, request, pk=None):
        """Xóa logo header hiện tại khỏi bộ nhớ và cấu hình biểu mẫu."""
        template = self.get_object()
        ok, err_msg = TemplateHeaderFooterService.delete_logo(template)
        if not ok:
            return Response({'error': err_msg}, status=status.HTTP_404_NOT_FOUND)
        return Response({'status': 'ok'}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='bulk-spacing', throttle_classes=[BulkBroadcastIntervalThrottle])
    def bulk_spacing(self, request, pk=None):
        """Áp dụng hoặc khôi phục định dạng hàng loạt cho các block."""
        template = self.get_object()
        payload, err = TemplateBulkSpacingService.execute_bulk(template, request.data)
        if err:
            return Response({"error": err}, status=status.HTTP_400_BAD_REQUEST)
        return Response(payload)

    @action(detail=True, methods=['post'], url_path='rollback-bulk-spacing', throttle_classes=[BulkBroadcastIntervalThrottle])
    def rollback_bulk_spacing(self, request, pk=None):
        """Hoàn tác lần áp dụng định dạng hàng loạt gần nhất từ snapshot."""
        template = self.get_object()
        restored, err = TemplateBulkSpacingService.rollback(template)
        if err:
            return Response({"error": err}, status=status.HTTP_404_NOT_FOUND)
        return Response({"status": "ok", "restored_count": restored})

    @staticmethod
    def _resolve_preview_syllabus(template, syllabus_id):
        """Tìm đề cương theo ID để dùng làm dữ liệu xem trước biểu mẫu."""
        if syllabus_id:
            return Syllabus.objects.filter(id=syllabus_id).first()
        return None

    @action(detail=True, methods=['post'], url_path='preview', throttle_classes=[DocxExportIntervalThrottle])
    def preview_template(self, request, pk=None):
        """API Render Template thành bản Preview DOCX."""
        template = self.get_object()
        syllabus = self._resolve_preview_syllabus(template, request.data.get('syllabus_id'))

        block_layout = dict(request.data.get('block_layout') or template.block_layout or {})
        if 'header_footer' in request.data:
            block_layout['header_footer'] = request.data['header_footer']

        try:
            renderer = ShellDocxRenderer()
            rendered_io = renderer.render(
                template=template,
                syllabus=syllabus,
                block_layout_override=block_layout,
            )

            temp_filename = f"previews/preview_template_{template.id}.docx"
            if default_storage.exists(temp_filename):
                default_storage.delete(temp_filename)
            saved_path = default_storage.save(temp_filename, ContentFile(rendered_io.read()))
            file_url = f"{request.build_absolute_uri(default_storage.url(saved_path))}?t={int(time.time())}"

            return Response({
                "preview_url": file_url,
                "document": {
                    "url": file_url,
                    "title": f"Bản xem trước - {template.name}.docx",
                },
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": f"Lỗi render preview: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=True, methods=['patch'], url_path=r'main-sections/(?P<ms_id>[^/.]+)/style')
    def update_main_section_style(self, request, pk=None, ms_id=None):
        """Cập nhật cấu hình định dạng cho một phần lớn của biểu mẫu."""
        template = self.get_object()
        ms = None
        if str(ms_id).isdigit():
            ms = TemplateMainSection.objects.filter(id=int(ms_id), template=template).first()
        if not ms:
            ms = TemplateMainSection.objects.filter(code=str(ms_id), template=template).first()
        if not ms:
            return Response({"error": "Không tìm thấy Phần lớn (MainSection)."}, status=status.HTTP_404_NOT_FOUND)

        style_config = request.data.get("style_config")
        if style_config is not None and not isinstance(style_config, dict):
            return Response({"error": "style_config phải là dict."}, status=status.HTTP_400_BAD_REQUEST)

        layout = dict(template.block_layout or {})
        main_styles = dict(layout.get("main_sections_style", {}))
        main_styles[str(ms.id)] = style_config or {}
        if ms.code:
            main_styles[str(ms.code)] = style_config or {}
        layout["main_sections_style"] = main_styles
        template.block_layout = layout
        template.save(update_fields=["block_layout"])

        return Response({"status": "ok", "style_config": main_styles[str(ms.id)]}, status=status.HTTP_200_OK)


class TemplateBlockView(viewsets.ModelViewSet):
    queryset = TemplateBlock.objects.all()
    serializer_class = TemplateBlockSerializer
    permission_classes = [perms.IsSpecialist | perms.IsAdmin]

    def get_queryset(self):
        """Lấy danh sách block đang hoạt động, tự đồng bộ nếu có template_id."""
        qs = TemplateBlock.objects.filter(is_active=True)
        template_id = self.request.query_params.get('template_id') or self.request.query_params.get('template')
        if template_id:
            try:
                from services.template_block_sync_service import TemplateBlockSyncService
                from syllabuses.models import TemplateSyllabus
                template = TemplateSyllabus.objects.filter(id=template_id).first()
                if template:
                    TemplateBlockSyncService.sync_blocks_for_template(template)
            except Exception:
                pass
            qs = qs.filter(template_id=template_id)
        return qs.order_by('position')

    def perform_destroy(self, instance):
        """Ẩn block bằng cách đặt cờ is_active thành False."""
        instance.is_active = False
        instance.save(update_fields=['is_active'])

    @staticmethod
    def _fallback_custom_columns_from_db(block):
        """Truy vấn danh sách cột tùy biến đang hoạt động của block từ CSDL."""
        cfg = block.config or {}
        table_code = cfg.get("table_code") or cfg.get("code")
        if not table_code:
            return []
        return list(
            CustomColumn.objects.filter(
                template_id=block.template_id,
                table_code=table_code,
                is_active=True,
            ).order_by("position", "id").values(
                "column_key", "column_label", "column_type", "default_value", "level"
            )
        )

    @action(detail=True, methods=['post'], url_path='preview-inline', throttle_classes=[PreviewInlineGreedyThrottle])
    def preview_inline(self, request, pk=None, template_id=None):
        """Tạo dữ liệu xem trước nội tuyến cho một block của biểu mẫu."""
        block = self.get_object()
        if template_id and str(block.template_id) != str(template_id):
            return Response({"error": "Block không thuộc template được chỉ định."}, status=status.HTTP_404_NOT_FOUND)

        style_config = request.data.get("style_config")
        if style_config is not None and not isinstance(style_config, dict):
            return Response({"error": "style_config phải là một dictionary."}, status=status.HTTP_400_BAD_REQUEST)

        custom_columns = request.data.get("custom_columns")
        if custom_columns is None:
            custom_columns = self._fallback_custom_columns_from_db(block)

        object_ids = request.data.get("object_ids")
        with_context = bool(request.data.get("with_context", False))

        block_config = request.data.get("config")

        try:
            from handlers.preview_builder import PreviewBuilder
            syllabus_id = request.data.get("syllabus_id")
            syllabus = Syllabus.objects.filter(id=syllabus_id).first() if syllabus_id else None
            data = PreviewBuilder.build(
                block,
                style_config=style_config,
                syllabus=syllabus,
                custom_columns=custom_columns,
                object_ids=object_ids,
                with_context=with_context,
                block_config=block_config,
            )
            return Response(data, status=status.HTTP_200_OK)
        except Exception:
            logger.exception("Preview inline failed for block %s", block.id)
            return Response({"error": "Không thể tạo bản xem trước."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @staticmethod
    def _create_batch_custom_columns(template_id, table_code, existing_count, new_cols):
        """Tạo hàng loạt cột tùy biến mới cho một bảng trong biểu mẫu."""
        created = []
        for idx, col_data in enumerate(new_cols):
            col_key = generate_custom_column_key(template_id, table_code)
            col = CustomColumn.objects.create(
                template_id=template_id,
                table_code=table_code,
                column_key=col_key,
                column_label=col_data.get("column_label", ""),
                column_type=col_data.get("column_type", "text"),
                default_value=col_data.get("default_value", ""),
                level=col_data.get("level", "root"),
                position=existing_count + idx + 1,
                is_active=True,
            )
            created.append({
                "id": col.id,
                "column_key": col.column_key,
                "column_label": col.column_label,
                "column_type": col.column_type,
                "default_value": col.default_value,
                "level": col.level,
                "table_code": col.table_code,
            })
        return created

    @staticmethod
    def _update_batch_custom_columns(template_id, updated_cols):
        """Cập nhật hàng loạt metadata các cột tùy biến hiện có."""
        updated_result = []
        for col_data in updated_cols:
            col_id = col_data.get("id")
            if not col_id:
                continue
            updated_rows = CustomColumn.objects.filter(
                id=col_id,
                template_id=template_id,
            ).update(
                column_label=col_data.get("column_label"),
                column_type=col_data.get("column_type"),
                default_value=col_data.get("default_value"),
                level=col_data.get("level", "root"),
            )
            if updated_rows <= 0:
                continue
            col = CustomColumn.objects.get(id=col_id)
            updated_result.append({
                "id": col.id,
                "column_key": col.column_key,
                "column_label": col.column_label,
                "column_type": col.column_type,
                "default_value": col.default_value,
                "level": col.level,
                "table_code": col.table_code,
            })
        return updated_result

    @staticmethod
    def _save_block_label_overrides(block, table_code: str, label_overrides: dict) -> None:
        """Lưu nhãn tùy chỉnh của bảng vào block_layout và đồng bộ schema."""
        if not label_overrides or not isinstance(label_overrides, dict):
            return
        tpl = block.template
        layout = dict(tpl.block_layout or {})
        all_overrides = dict(layout.get("label_overrides") or {})
        clean = dict(label_overrides)
        while any(isinstance(k, str) and k.lower() == table_code.lower() for k in clean.keys()):
            for k in list(clean.keys()):
                if isinstance(k, str) and k.lower() == table_code.lower() and isinstance(clean[k], dict):
                    clean = dict(clean[k])
                    break
        all_overrides[table_code] = clean
        layout["label_overrides"] = all_overrides
        tpl.block_layout = layout
        tpl.save(update_fields=["block_layout"])
        TemplateBlockView._sync_custom_table_schema(block, table_code, clean)

    @staticmethod
    def _sync_custom_table_schema(block, table_code: str, clean_overrides: dict) -> None:
        """Đồng bộ tiêu đề cột từ label_overrides vào schema bảng biểu mẫu."""
        from syllabuses.models import TemplateTableSubSection
        tpl_sub = TemplateTableSubSection.objects.filter(
            main_section__template_id=block.template_id,
            code=table_code,
        ).first()
        if not tpl_sub or not tpl_sub.table_schema:
            return
        sch = dict(tpl_sub.table_schema)
        if "rowTitle" in clean_overrides:
            sch["firstColumnHeader"] = clean_overrides["rowTitle"]
        for c in sch.get("columns", []):
            cid = c.get("field") or c.get("id")
            if cid and cid in clean_overrides:
                c["headerName"] = clean_overrides[cid]
        tpl_sub.table_schema = sch
        tpl_sub.save(update_fields=["table_schema"])
        b_cfg = dict(block.config or {})
        b_cfg["table_schema"] = sch
        block.config = b_cfg
        block.save(update_fields=["config"])

    @classmethod
    def _sync_schedule_activity_types(cls, config: dict, table_code: str) -> dict:
        """Chuẩn hóa và kiểm tra danh sách hoạt động dạy học trong config."""
        if table_code not in {"teaching_schedule", "teaching_sessions"}:
            return config
        if not isinstance(config, dict) or "activity_types" not in config:
            return config

        raw_list = config.get("activity_types")
        if not isinstance(raw_list, list) or len(raw_list) == 0:
            raise ValueError("Kế hoạch giảng dạy cần tối thiểu 1 hoạt động dạy và học.")

        resolved = []
        seen_names = set()
        for idx, item in enumerate(raw_list):
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            norm = name.lower()
            if not name or norm in seen_names:
                continue
            seen_names.add(norm)
            resolved.append({"id": idx + 1, "name": name})

        if not resolved:
            raise ValueError("Kế hoạch giảng dạy cần tối thiểu 1 hoạt động dạy và học hợp lệ.")

        next_cfg = dict(config)
        next_cfg["activity_types"] = resolved
        return next_cfg

    @staticmethod
    def _clear_stale_draft_overrides(block, cfg: dict) -> None:
        """Xóa cấu hình nháp cũ của block trong block_layout sau khi lưu."""
        tpl = block.template
        layout = dict(tpl.block_layout or {})
        changed = False
        candidate_keys = {
            k for k in (block.code, (block.config or {}).get("code"), cfg.get("code")) if k
        }
        for section_key in ("block_styles", "block_configs"):
            section_map = layout.get(section_key)
            if not isinstance(section_map, dict):
                continue
            next_map = dict(section_map)
            if [k for k in candidate_keys if next_map.pop(k, None) is not None]:
                layout[section_key] = next_map
                changed = True
        if changed:
            tpl.block_layout = layout
            tpl.save(update_fields=["block_layout"])

    @action(detail=True, methods=['post'], url_path='batch-save', throttle_classes=[WriteGreedyThrottle])
    def batch_save(self, request, pk=None, template_id=None):
        """Lưu đồng bộ style, config, nhãn tùy chỉnh và cột tùy biến của block."""
        block = self.get_object()
        if template_id and str(block.template_id) != str(template_id):
            return Response({"error": "Block không thuộc template."}, status=status.HTTP_404_NOT_FOUND)

        style_config = request.data.get("style_config")
        config = request.data.get("config")
        label_overrides = request.data.get("label_overrides")
        new_cols = request.data.get("new_custom_columns") or []
        updated_cols = request.data.get("updated_custom_columns") or []

        cfg = config if config is not None else (block.config or {})
        table_code = cfg.get("table_code") or cfg.get("code") or block.code.lower()
        existing_count = CustomColumn.objects.filter(
            template_id=block.template_id, table_code=table_code, is_active=True
        ).count()

        if existing_count + len(new_cols) > 10:
            return Response({"error": "Vượt quá giới hạn 10 cột tùy biến cho mỗi bảng."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                if style_config is not None:
                    block.style_config = style_config
                if config is not None:
                    block.config = self._sync_schedule_activity_types(config, table_code)
                block.save()

                if label_overrides is not None:
                    self._save_block_label_overrides(block, table_code, label_overrides)

                self._clear_stale_draft_overrides(block, cfg)

                updated = self._update_batch_custom_columns(block.template_id, updated_cols)
                created = self._create_batch_custom_columns(block.template_id, table_code, existing_count, new_cols)

            return Response({
                "block": TemplateBlockSerializer(block).data,
                "block_layout": block.template.block_layout,
                "created_custom_columns": created,
                "updated_custom_columns": updated,
            }, status=status.HTTP_200_OK)
        except ValueError as val_err:
            return Response({"error": str(val_err)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception:
            logger.exception("Batch save failed for block %s", block.id)
            return Response({"error": "Không thể lưu."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class CustomColumnView(viewsets.ModelViewSet):
    queryset = CustomColumn.objects.all()
    serializer_class = CustomColumnSerializer
    permission_classes = [perms.IsSpecialist | perms.IsAdmin]

    def get_permissions(self):
        """Cho phép người dùng đăng nhập xem và yêu cầu quản trị khi sửa."""
        if self.action in ['list', 'retrieve']:
            return [permissions.IsAuthenticated()]
        return [(perms.IsSpecialist | perms.IsAdmin)()]

    def get_queryset(self):
        """Lọc cột tùy biến đang hoạt động theo template_id và table_code."""
        qs = CustomColumn.objects.filter(is_active=True)
        template_id = self.request.query_params.get('template_id')
        table_code = self.request.query_params.get('table_code')
        if template_id:
            qs = qs.filter(template_id=template_id)
        if table_code:
            qs = qs.filter(table_code=table_code)
        return qs.order_by('table_code', 'position')

    def perform_destroy(self, instance):
        """Xóa mềm cột tùy biến bằng cách tắt cờ is_active."""
        instance.is_active = False
        instance.save(update_fields=['is_active'])

    def perform_update(self, serializer):
        """Lưu thông tin cập nhật của cột tùy biến."""
        serializer.save()

class FacultyView(mixins.ListModelMixin,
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

class MajorView(mixins.ListModelMixin,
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

    def create(self, request, *args, **kwargs):
        """Tạo mới chuyên ngành đào tạo sau khi xác thực dữ liệu."""
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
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



class AttributeGroupView(viewsets.ModelViewSet):
    queryset = AttributeGroup.objects.prefetch_related('attribute_values').all().order_by('id')
    serializer_class = AttributeGroupListSerializer
    pagination_class = None

    def get_permissions(self):
        """Cho phép đăng nhập xem nhóm thuộc tính, quản trị viên mới được sửa."""
        if self.action in ['list', 'retrieve']:
            return [permissions.IsAuthenticated()]
        return [(perms.IsAdmin | perms.IsSpecialist)()]

    def create(self, request, *args, **kwargs):
        """Tạo mới nhóm thuộc tính kèm danh sách giá trị khởi tạo."""
        name = request.data.get('name', '').strip()
        if not name:
            return Response({'error': 'Tên nhóm danh mục không được để trống.'}, status=status.HTTP_400_BAD_REQUEST)
        if AttributeGroup.objects.filter(name__iexact=name).exists():
            return Response({'error': f'Nhóm danh mục "{name}" đã tồn tại.'}, status=status.HTTP_400_BAD_REQUEST)

        group = AttributeGroup.objects.create(name=name)
        values = request.data.get('values', [])
        if isinstance(values, list):
            for v in values:
                val_text = str(v).strip()
                if val_text:
                    AttributeValue.objects.create(attribute_group=group, name_value=val_text)

        serializer = AttributeGroupListSerializer(group)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], url_path='values')
    def add_value(self, request, pk=None):
        """Thêm một giá trị mới vào nhóm thuộc tính."""
        group = self.get_object()
        val_name = str(request.data.get('name_value') or request.data.get('name') or '').strip()
        if not val_name:
            return Response({'error': 'Tên giá trị không được để trống.'}, status=status.HTTP_400_BAD_REQUEST)
        if AttributeValue.objects.filter(attribute_group=group, name_value__iexact=val_name).exists():
            return Response({'error': f'Giá trị "{val_name}" đã tồn tại trong nhóm.'}, status=status.HTTP_400_BAD_REQUEST)

        val = AttributeValue.objects.create(attribute_group=group, name_value=val_name)
        from syllabuses.serializer import AttributeValueBasicSerializer
        return Response(AttributeValueBasicSerializer(val).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['patch', 'delete'], url_path=r'values/(?P<val_id>\d+)')
    def manage_value(self, request, pk=None, val_id=None):
        """Đổi tên hoặc xóa một giá trị thuộc nhóm thuộc tính."""
        group = self.get_object()
        val = AttributeValue.objects.filter(attribute_group=group, id=val_id).first()
        if not val:
            return Response({'error': 'Giá trị không tồn tại trong nhóm này.'}, status=status.HTTP_404_NOT_FOUND)

        if request.method == 'DELETE':
            val.delete()
            return Response({'message': 'Đã xóa giá trị thành công.'}, status=status.HTTP_200_OK)

        new_name = str(request.data.get('name_value') or request.data.get('name') or '').strip()
        if not new_name:
            return Response({'error': 'Tên giá trị không được để trống.'}, status=status.HTTP_400_BAD_REQUEST)
        val.name_value = new_name
        val.save(update_fields=['name_value'])
        from syllabuses.serializer import AttributeValueBasicSerializer
        return Response(AttributeValueBasicSerializer(val).data, status=status.HTTP_200_OK)

class TypeRequirementView(viewsets.ViewSet, generics.ListAPIView):
    queryset = TypeRequirement.objects.all()
    serializer_class = TypeRequirementSerializer
    permission_classes = [permissions.IsAuthenticated]

class ProgrammeLearningOutcomeView(mixins.ListModelMixin,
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

class TypeLearningMaterialsView(viewsets.ViewSet, generics.ListAPIView):
    queryset = TypeLearningMaterial.objects.all()
    serializer_class = TypeRequirementSerializer
    permission_classes = [permissions.IsAuthenticated]

class ScheduleView(viewsets.ViewSet, generics.ListAPIView, generics.CreateAPIView):
    queryset = ScheduleGroup.objects.all()
    serializer_class = ScheduleGroupSerializer
    permission_classes = [permissions.IsAuthenticated]

class ExportSyllabusDocxView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [DocxExportIntervalThrottle]

    def get(self, request, syllabus_id):
        """Xuất file DOCX chính thức cho đề cương đã được phê duyệt."""
        syllabus = Syllabus.objects.filter(id=syllabus_id).first()
        if not syllabus:
            return HttpResponse("Không tìm thấy đề cương.", status=404)

        if not syllabus.is_approved:
            return HttpResponse(
                "Đề cương chưa được Lãnh đạo Khoa phê duyệt. Không thể xuất file ban hành chính thức.",
                status=400,
                content_type="text/plain; charset=utf-8"
            )

        try:
            buffer = self._render_docx(syllabus)
            response = HttpResponse(
                buffer.getvalue(),
                content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
            )
            response['Content-Disposition'] = f'attachment; filename="DeCuong_ChiTiet_{syllabus_id}.docx"'
            return response
        except Exception as e:
            return HttpResponse(f"Đã xảy ra lỗi xuất file: {str(e)}", status=500)

    @staticmethod
    def _render_docx(syllabus):
        """Chọn bộ render phù hợp để xuất đề cương ra luồng DOCX."""
        template = getattr(syllabus, 'template', None)
        if template and template.blocks.filter(is_active=True).exists():
            renderer = ShellDocxRenderer()
            return renderer.render(template=template, syllabus=syllabus)

        target_file = getattr(template, 'file_clean', None) or getattr(template, 'file', None)
        if target_file:
            with target_file.open('rb') as f:
                template_bytes = f.read()
            layout = template.block_layout or _default_block_layout()
            renderer = BlockStyleDocxRenderer(template_bytes, layout)
            from syllabuses.serializer import SyllabusDetailSerializer
            syllabus_json = SyllabusDetailSerializer(syllabus).data
            return renderer.render(syllabus, syllabus_json=syllabus_json)

        renderer = SyllabusDocxRenderer(syllabus_id=syllabus.id)
        return renderer.render()

def _authenticate_sse_request(request):
    """Xác thực người dùng cho kết nối SSE qua OAuth2 header hoặc query token."""
    from oauth2_provider.contrib.rest_framework import OAuth2Authentication
    from oauth2_provider.models import AccessToken

    auth_result = OAuth2Authentication().authenticate(request)
    if auth_result and auth_result[0] and auth_result[0].is_active:
        return auth_result[0]

    raw_token = request.GET.get('token', '').strip()
    if not raw_token:
        return None

    access_token = AccessToken.objects.select_related('user').filter(token=raw_token).first()
    if not access_token or not access_token.is_valid():
        return None
    if not access_token.user or not access_token.user.is_active:
        return None
    return access_token.user


class NotificationView(viewsets.GenericViewSet):
    """Quản lý thông báo của người dùng đăng nhập (sắp xếp mới nhất, có phân trang)."""

    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = NotificationPagination

    def get_queryset(self):
        """Lấy danh sách thông báo của người dùng hiện tại theo thứ tự mới nhất."""
        return Notification.objects.filter(recipient=self.request.user).order_by('-created_at', '-id')

    def list(self, request, *args, **kwargs):
        """Trả về danh sách thông báo có phân trang kèm số thông báo chưa đọc."""
        queryset = self.get_queryset()
        unread_count = queryset.filter(is_read=False).count()
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            response = self.get_paginated_response(serializer.data)
            response.data['unread_count'] = unread_count
            return response
        serializer = self.get_serializer(queryset, many=True)
        return Response({'unread_count': unread_count, 'results': serializer.data})

    @action(detail=True, methods=['patch'], url_path='read')
    def mark_read(self, request, pk=None):
        """Đánh dấu một thông báo là đã đọc và trả về số chưa đọc còn lại."""
        notif = self.get_queryset().filter(pk=pk).first()
        if not notif:
            return Response({'error': 'Không tìm thấy thông báo.'}, status=status.HTTP_404_NOT_FOUND)
        if not notif.is_read:
            notif.is_read = True
            notif.save(update_fields=['is_read'])
        unread_count = self.get_queryset().filter(is_read=False).count()
        data = self.get_serializer(notif).data
        data['unread_count'] = unread_count
        return Response(data, status=status.HTTP_200_OK)

    @action(detail=False, methods=['post'], url_path='read-all')
    def read_all(self, request):
        """Đánh dấu tất cả thông báo chưa đọc của người dùng là đã đọc."""
        updated = self.get_queryset().filter(is_read=False).update(is_read=True)
        return Response({'updated_count': updated, 'unread_count': 0}, status=status.HTTP_200_OK)


# [Kỹ thuật: Per-User SSE Channel (Server-Sent Events + Redis Pub/Sub)]
# Dùng Python generator (yield) kết hợp StreamingHttpResponse để đẩy sự kiện
# realtime qua kênh riêng `user_notify:<id>`. Header `X-Accel-Buffering: no`
# buộc reverse proxy (Nginx) gửi từng chunk ngay thay vì gom buffer.
def sse_sync_stream(request):
    """Mở luồng SSE lắng nghe sự kiện đồng bộ và thông báo từ Redis."""
    user = _authenticate_sse_request(request)
    if not user:
        return HttpResponse("Unauthorized", status=401)

    user_channel = f"user_notify:{user.id}"

    def event_stream():
        """Lắng nghe các kênh Redis Pub/Sub và phát sự kiện SSE."""
        r = redis.StrictRedis(host='localhost', port=6379, db=0)
        pubsub = r.pubsub()
        pubsub.subscribe('syllabus_sync_channel', 'template_style_channel', user_channel)

        for message in pubsub.listen():
            if message['type'] == 'message':
                yield f"data: {message['data'].decode('utf-8')}\n\n"

    response = StreamingHttpResponse(event_stream(), content_type='text/event-stream')
    response['Cache-Control'] = 'no-cache'
    response['X-Accel-Buffering'] = 'no'
    return response

class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthIntervalThrottle]

    def post(self, request):
        """Đăng ký tài khoản người dùng mới thông qua UserService."""
        result, status_code = UserService.register_user(request.data)
        return Response(result, status=status_code)
@method_decorator(csrf_exempt, name='dispatch')
class CustomOauth2TokenView(TokenView):
    def post(self, request, *args, **kwargs):
        """Kiểm tra thông tin đăng nhập, cấp phát OAuth2 token và cập nhật thời gian đăng nhập cuối."""
        grant_type = request.POST.get('grant_type') or request.POST.get('grand_type')
        clean_username = ""

        if grant_type == "password":
            username = request.POST.get('username', '')
            password = request.POST.get('password', '')

            clean_username = username.strip() if username else ""
            if not clean_username:
                return JsonResponse({
                    "error": "invalid_request",
                    "error_description": "Tên đăng nhập không được để trống hoặc chỉ chứa khoảng trắng."
                }, status=400)

            if len(clean_username) < 3:
                return JsonResponse({
                    "error": "invalid_request",
                    "error_description": "Tên đăng nhập phải có ít nhất 3 ký tự."
                }, status=400)

            if not password:
                return JsonResponse({
                    "error": "invalid_request",
                    "error_description": "Mật khẩu không được để trống."
                }, status=400)

            request.POST._mutable = True
            request.POST['username'] = clean_username
            request.POST._mutable = False

        response = super().post(request, *args, **kwargs)
        if response.status_code == 200 and grant_type == "password" and clean_username:
            User.objects.filter(username=clean_username).update(last_login=timezone.now())
        return response