"""Views quản lý đề cương môn học và xuất file DOCX."""
from datetime import datetime
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from handlers.block_style_renderer import BlockStyleDocxRenderer
from handlers.block_style_validator import (
    get_default_block_layout as _default_block_layout,
)
from handlers.renderer import SyllabusDocxRenderer
from handlers.shell_renderer import ShellDocxRenderer
from rest_framework import (
    permissions,
    status,
    viewsets,
)
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from services.cache.distributed_lock import RedisDistributedLock
from services.cache.docx_cache_service import DocxCacheService
from services.realtime.notify_service import NotifyService
from services.cache.syllabus_cache_service import SyllabusCacheService
from syllabuses.core import perms
from syllabuses.core.filters import SyllabusFilter
from syllabuses.models import (
    Assessment,
    CourseLearningOutcome,
    CustomColumn,
    CustomColumnValue,
    LearningMaterial,
    Syllabus,
)
from syllabuses.core.paginators import SyllabusPagination
from syllabuses.serializer import (
    CustomColumnValueSerializer,
    SyllabusDetailSerializer,
    SyllabusSerializer,
)
from syllabuses.core.throttles import (
    DocxExportIntervalThrottle,
    ReadGreedyThrottle,
    WriteGreedyThrottle,
)

class SyllabusView(viewsets.ModelViewSet):
    throttle_classes = [ReadGreedyThrottle, WriteGreedyThrottle]
    queryset = Syllabus.objects.select_related(
        'subject__credit', 'faculty', 'lecturer__user', 'lecturer__faculty', 'approved_by', 'template'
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

    def _filter_queryset_by_role(self, query):
        """Lọc queryset đề cương theo vai trò và quyền sở hữu của user hiện tại."""
        user = self.request.user
        if not user.is_authenticated:
            return query.none()
        if user.is_superuser or getattr(user, 'user_role', None) in ['admin', 'specialist']:
            return query
        lecturer = getattr(user, 'lecturer_profile', None)
        if lecturer and lecturer.is_leader and lecturer.faculty_id:
            return query.filter(Q(lecturer__user=user) | Q(faculty_id=lecturer.faculty_id))
        return query.filter(lecturer__user=user)

    def get_queryset(self):
        """Lọc danh sách đề cương theo quyền truy cập và prefetch sâu khi xem chi tiết."""
        query = self._filter_queryset_by_role(self.queryset)
        if self.action in ['retrieve', 'update', 'partial_update']:
            query = query.prefetch_related(
                'main_sections__sub_sections__textsubsection',
                'main_sections__sub_sections__selectionsubsection__attribute_group',
                'main_sections__sub_sections__selectionsubsection__selected_values__attribute_group',
                'main_sections__sub_sections__referencesubsection',
                'main_sections__sub_sections__tablesubsection',
                'signatures',
            )
        return query

    def retrieve(self, request, *args, **kwargs):
        """Trả về chi tiết đề cương có Redis cache (1 SQL RBAC check khi cache hit)."""
        pk = kwargs.get(self.lookup_field or 'pk')
        meta = (
            self._filter_queryset_by_role(Syllabus.objects.all())
            .filter(pk=pk)
            .values('id', 'revision', 'template_id')
            .first()
        )
        if not meta:
            return super().retrieve(request, *args, **kwargs)

        cached = SyllabusCacheService.get_detail(
            meta['id'], meta['revision'], meta['template_id']
        )
        if cached is not None:
            return Response(cached, status=status.HTTP_200_OK)

        response = super().retrieve(request, *args, **kwargs)
        if response.status_code == status.HTTP_200_OK and isinstance(response.data, dict):
            SyllabusCacheService.set_detail(
                meta['id'], meta['revision'], meta['template_id'], dict(response.data)
            )
        return response

    def perform_destroy(self, instance):
        """Xóa đề cương và vô hiệu hóa cache chi tiết tương ứng."""
        syllabus_id = instance.id
        super().perform_destroy(instance)
        SyllabusCacheService.invalidate_syllabus(syllabus_id)

    def _can_edit_syllabus(self, user, syllabus) -> bool:
        """Kiểm tra người dùng có quyền chỉnh sửa nội dung đề cương hay không."""
        if user.is_superuser or getattr(user, 'user_role', None) in ['admin', 'specialist']:
            return True
        lecturer_user_id = getattr(getattr(syllabus, 'lecturer', None), 'user_id', None)
        return lecturer_user_id == user.id

    def perform_update(self, serializer):
        """Kiểm tra quyền sở hữu, trạng thái duyệt, hạn biên soạn và lưu lịch sử chỉnh sửa."""
        instance = serializer.instance
        if instance and not self._can_edit_syllabus(self.request.user, instance):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied(
                "Người phê duyệt không có quyền chỉnh sửa nội dung đề cương của giảng viên."
            )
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

        old_user_id = getattr(getattr(instance, 'lecturer', None), 'user_id', None)
        old_start = instance.start_date_edition if instance else None
        old_end = instance.end_date_edition if instance else None

        syllabus = serializer.save(edit_date=edit_msg)
        SyllabusCacheService.invalidate_syllabus(syllabus.id)

        new_user_id = getattr(getattr(syllabus, 'lecturer', None), 'user_id', None)

        if new_user_id != old_user_id:
            NotifyService.notify_syllabus_assignment_changed(syllabus, old_user_id=old_user_id, new_user_id=new_user_id)
        if syllabus.start_date_edition != old_start or syllabus.end_date_edition != old_end:
            NotifyService.notify_syllabus_deadline_updated(syllabus=syllabus)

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
        SyllabusCacheService.invalidate_syllabuses(ids)
        NotifyService.notify_bulk_deadlines_updated(syllabus_ids=ids)
        return Response({"msg": f"Đã cập nhật {len(ids)} đề cương."}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['get'], url_path='clos')
    def get_clos(self, request, pk=None):
        """Trả về danh sách chuẩn đầu ra môn học (CLO) của đề cương."""
        syllabus = self.get_object()
        clos = CourseLearningOutcome.objects.filter(
            course_objective__syllabus=syllabus
        ).select_related('course_objective')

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
            qs = CustomColumnValue.objects.filter(column__template=template).select_related('column')
            table_code = request.query_params.get('table_code')
            object_id = request.query_params.get('object_id')
            if table_code:
                qs = qs.filter(column__table_code=table_code)
            if object_id:
                qs = qs.filter(object_id=str(object_id))
            return Response(CustomColumnValueSerializer(qs, many=True).data)

        if not self._can_edit_syllabus(request.user, syllabus):
            return Response(
                {"err_msg": "Người phê duyệt không có quyền chỉnh sửa nội dung đề cương của giảng viên."},
                status=status.HTTP_403_FORBIDDEN,
            )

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
            'msg': f'Đã lưu {len(saved)} giá trị tùy biến.',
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
        from services.syllabus.signature_service import SignatureService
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

        from services.syllabus.signature_service import SignatureService
        sig, err = SignatureService.sign_syllabus(
            user=request.user,
            syllabus=syllabus,
            role=role,
            image_raw=image_data,
            title=title,
        )
        if not sig:
            return Response({'err_msg': err}, status=status.HTTP_400_BAD_REQUEST)

        SyllabusCacheService.invalidate_syllabus(syllabus.id)
        from syllabuses.serializer import SyllabusSignatureSerializer
        return Response(SyllabusSignatureSerializer(sig).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='approve',
            permission_classes=[permissions.IsAuthenticated])
    def approve_syllabus(self, request, pk=None):
        """Kiểm tra điều kiện hợp lệ và phê duyệt đề cương."""
        with RedisDistributedLock(f"lock:syllabus_approve:{pk}", timeout=15) as lock:
            if not lock.acquired:
                return Response(
                    {"err_msg": "Đề cương đang được xử lý duyệt, vui lòng thử lại."},
                    status=status.HTTP_409_CONFLICT,
                )
            return self._execute_approve(request)

    def _execute_approve(self, request):
        """Thực thi kiểm tra nghiệp vụ và chuyển trạng thái phê duyệt đề cương."""
        syllabus = self.get_object()
        if not self._can_approve_syllabus(request.user, syllabus):
            return Response(
                {"err_msg": "Chỉ Lãnh đạo Khoa phụ trách hoặc Quản trị viên mới có quyền phê duyệt đề cương."},
                status=status.HTTP_403_FORBIDDEN
            )

        is_admin = request.user.is_superuser or getattr(request.user, 'user_role', None) in ['admin', 'specialist']
        if not is_admin and syllabus.lecturer and syllabus.lecturer.user_id == request.user.id:
            return Response(
                {"err_msg": "Bạn là giảng viên biên soạn đề cương này nên không thể tự phê duyệt theo quy định BR-04. Vui lòng chuyển cho Lãnh đạo khác của Khoa phê duyệt."},
                status=status.HTTP_403_FORBIDDEN
            )

        from services.syllabus.signature_service import SignatureService
        from syllabuses.models import TeachingSession, Assessment, Method, SyllabusSignature

        active_codes = SignatureService.get_syllabus_subsection_codes(syllabus)
        has_schedule = SignatureService._has_section_code(active_codes, "teaching_sessions", "teaching_schedule")
        has_assessment = SignatureService._has_section_code(active_codes, "assessment_method", "assessment_methods")

        if has_schedule and not TeachingSession.objects.filter(syllabus=syllabus).exists():
            return Response(
                {"err_msg": "Đề cương chưa có Kế hoạch giảng dạy. Không thể phê duyệt."},
                status=status.HTTP_400_BAD_REQUEST
            )
        if has_assessment and not Assessment.objects.filter(syllabus=syllabus).exists():
            return Response(
                {"err_msg": "Đề cương chưa có Phương pháp đánh giá. Không thể phê duyệt."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if has_assessment:
            methods = Method.objects.filter(assessment__syllabus=syllabus)
            total_weight = sum(m.weight for m in methods if m.weight is not None)
            if not methods.exists() or total_weight != 100:
                return Response(
                    {"err_msg": f"Tổng trọng số các phương pháp đánh giá phải bằng đúng 100% theo quy định BR-02 (hiện tại: {total_weight}%). Không thể phê duyệt."},
                    status=status.HTTP_400_BAD_REQUEST
                )

        has_lec_sig = SyllabusSignature.objects.filter(
            syllabus=syllabus,
            role=SyllabusSignature.SignatureRole.LECTURER,
            status=SyllabusSignature.SignatureStatus.SIGNED,
        ).exists()
        if not has_lec_sig:
            return Response(
                {"err_msg": "Giảng viên biên soạn chưa ký số xác nhận đề cương. Vui lòng yêu cầu giảng viên ký số trước khi phê duyệt."},
                status=status.HTTP_400_BAD_REQUEST
            )

        syllabus.status = Syllabus.Status.APPROVED
        syllabus.approved_by = request.user
        syllabus.approved_date = timezone.now()
        syllabus.save(update_fields=['status', 'approved_by', 'approved_date'])
        SyllabusCacheService.invalidate_syllabus(syllabus.id)
        NotifyService.notify_lecturer_syllabus(
            syllabus,
            f'Đề cương "{syllabus.name}" đã được phê duyệt.',
        )
        return Response({
            "msg": "Phê duyệt đề cương thành công.",
            "status": syllabus.status,
            "approved_by": request.user.get_full_name() or request.user.username,
            "approved_date": syllabus.approved_date.strftime("%d/%m/%Y %H:%M")
        }, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='unapprove',
            permission_classes=[permissions.IsAuthenticated])
    def unapprove_syllabus(self, request, pk=None):
        """Hủy phê duyệt đề cương, chuyển về Bản nháp và thông báo giảng viên."""
        with RedisDistributedLock(f"lock:syllabus_approve:{pk}", timeout=15) as lock:
            if not lock.acquired:
                return Response(
                    {"err_msg": "Đề cương đang được xử lý duyệt, vui lòng thử lại."},
                    status=status.HTTP_409_CONFLICT,
                )
            return self._execute_unapprove(request)

    def _execute_unapprove(self, request):
        """Thực thi hủy phê duyệt đề cương và cập nhật trạng thái chữ ký."""
        syllabus = self.get_object()
        if not self._can_approve_syllabus(request.user, syllabus):
            return Response(
                {"err_msg": "Chỉ Lãnh đạo Khoa phụ trách hoặc Quản trị viên mới có quyền hủy phê duyệt đề cương."},
                status=status.HTTP_403_FORBIDDEN
            )
        reason = str(request.data.get('reason') or '').strip()
        syllabus.status = Syllabus.Status.DRAFT
        syllabus.approved_by = None
        syllabus.approved_date = None
        syllabus.save(update_fields=['status', 'approved_by', 'approved_date'])
        SyllabusCacheService.invalidate_syllabus(syllabus.id)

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
            "msg": "Đã hủy phê duyệt, đề cương đã chuyển về trạng thái Bản nháp.",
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


class ExportSyllabusDocxView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [DocxExportIntervalThrottle]

    def get(self, request, syllabus_id):
        """Xuất file DOCX chính thức cho đề cương đã được phê duyệt."""
        syllabus = Syllabus.objects.select_related('template').filter(id=syllabus_id).first()
        if not syllabus:
            return HttpResponse("Không tìm thấy đề cương.", status=404)

        if not syllabus.is_approved:
            return HttpResponse(
                "Đề cương chưa được Lãnh đạo Khoa phê duyệt. Không thể xuất tệp ban hành chính thức.",
                status=status.HTTP_409_CONFLICT,
                content_type="text/plain; charset=utf-8"
            )

        cache_key = DocxCacheService.build_export_key(syllabus, getattr(syllabus, 'template', None))
        cached_bytes = DocxCacheService.get_docx_bytes(cache_key)
        if cached_bytes is not None:
            response = HttpResponse(
                cached_bytes,
                content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
            )
            response['Content-Disposition'] = f'attachment; filename="DeCuong_ChiTiet_{syllabus_id}.docx"'
            response['X-Docx-Cache'] = 'HIT'
            return response

        try:
            full_syllabus = (
                Syllabus.objects.select_related(
                    'subject__credit',
                    'faculty',
                    'lecturer__user',
                    'lecturer__faculty',
                    'approved_by',
                    'template',
                )
                .prefetch_related(
                    'training_programs',
                    'main_sections__sub_sections__textsubsection',
                    'main_sections__sub_sections__selectionsubsection__attribute_group',
                    'main_sections__sub_sections__selectionsubsection__selected_values__attribute_group',
                    'main_sections__sub_sections__referencesubsection',
                    'main_sections__sub_sections__tablesubsection',
                )
                .filter(id=syllabus_id)
                .first()
            )
            buffer = self._render_docx(full_syllabus or syllabus)
            docx_bytes = buffer.getvalue()
            DocxCacheService.set_docx_bytes(cache_key, docx_bytes)
            response = HttpResponse(
                docx_bytes,
                content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
            )
            response['Content-Disposition'] = f'attachment; filename="DeCuong_ChiTiet_{syllabus_id}.docx"'
            response['X-Docx-Cache'] = 'MISS'
            return response
        except Exception as e:
            return HttpResponse(f"Đã xảy ra lỗi khi xuất tệp: {str(e)}", status=500)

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
