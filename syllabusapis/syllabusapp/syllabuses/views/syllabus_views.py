from datetime import datetime
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from handlers.shell_renderer import ShellDocxRenderer
from rest_framework import (
    permissions,
    status,
    viewsets,
)
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from services.cache.distributed_lock import RedisDistributedLock
from services.cache.docx_cache_service import DocxCacheService
from services.realtime.notify_service import NotifyService
from services.cache.syllabus_cache_service import SyllabusCacheService
from services.syllabus.pdf_converter_service import PdfConversionError, PdfConverterService
from syllabuses.core import perms
from syllabuses.core.filters import SyllabusFilter
from syllabuses.models import (
    CustomColumn,
    CustomColumnValue,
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
        if self.action in ['retrieve', 'update', 'partial_update']:
            return SyllabusDetailSerializer
        return SyllabusSerializer

    def get_permissions(self):
        if self.action == 'create':
            return [perms.IsAdmin()]
        if self.action == 'bulk_update_deadlines':
            return [(perms.IsAdmin | perms.IsSpecialist)()]
        return [permissions.IsAuthenticated()]

    def _filter_queryset_by_role(self, query):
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
        if user.is_superuser or getattr(user, 'user_role', None) in ['admin', 'specialist']:
            return True
        lecturer_user_id = getattr(getattr(syllabus, 'lecturer', None), 'user_id', None)
        return lecturer_user_id == user.id

    def perform_update(self, serializer):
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

    @action(detail=True, methods=['get', 'post', 'put'], url_path='custom-values')
    def custom_values(self, request, pk=None):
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

    @action(detail=True, methods=['get'], url_path='validation-status',
            permission_classes=[permissions.IsAuthenticated])
    def validation_status(self, request, pk=None):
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
        with RedisDistributedLock(f"lock:syllabus_approve:{pk}", timeout=15) as lock:
            if not lock.acquired:
                return Response(
                    {"err_msg": "Đề cương đang được xử lý duyệt, vui lòng thử lại."},
                    status=status.HTTP_409_CONFLICT,
                )
            return self._execute_approve(request)

    def _execute_approve(self, request):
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
        from handlers.activity_utils import TEACHING_SESSIONS_CODE
        from syllabuses.models import TeachingSession, Assessment, Method, SyllabusSignature

        active_codes = SignatureService.get_syllabus_subsection_codes(syllabus)
        has_schedule = SignatureService._has_section_code(active_codes, TEACHING_SESSIONS_CODE)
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
        with RedisDistributedLock(f"lock:syllabus_approve:{pk}", timeout=15) as lock:
            if not lock.acquired:
                return Response(
                    {"err_msg": "Đề cương đang được xử lý duyệt, vui lòng thử lại."},
                    status=status.HTTP_409_CONFLICT,
                )
            return self._execute_unapprove(request)

    def _execute_unapprove(self, request):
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
        if user.is_superuser or getattr(user, 'user_role', None) in ['admin', 'specialist']:
            return True
        lecturer = getattr(user, 'lecturer_profile', None)
        if not lecturer or not lecturer.is_leader:
            return False
        if not syllabus.faculty_id or lecturer.faculty_id != syllabus.faculty_id:
            return False
        return True


class ExportSyllabusDocxView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [DocxExportIntervalThrottle]
    DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    PDF_CONTENT_TYPE = "application/pdf"
    SUPPORTED_FILE_TYPES = {"docx", "pdf"}

    @staticmethod
    def _can_export_syllabus(user, syllabus) -> bool:
        if not user or not user.is_authenticated:
            return False
        if user.is_superuser or getattr(user, 'user_role', None) == 'admin':
            return True
        lecturer_user_id = getattr(getattr(syllabus, 'lecturer', None), 'user_id', None)
        if lecturer_user_id and lecturer_user_id == user.id:
            return True
        lecturer = getattr(user, 'lecturer_profile', None)
        if lecturer and lecturer.is_leader and syllabus.faculty_id and lecturer.faculty_id == syllabus.faculty_id:
            return True
        return False

    @staticmethod
    def _build_file_response(
        file_bytes: bytes,
        content_type: str,
        filename: str,
        cache_header: str,
        cache_status: str,
    ) -> HttpResponse:
        response = HttpResponse(file_bytes, content_type=content_type)
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        response[cache_header] = cache_status
        return response

    @staticmethod
    def _load_full_syllabus(syllabus_id: int):
        return (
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

    def _get_or_render_docx_bytes(self, syllabus) -> tuple[bytes, str]:
        cache_key = DocxCacheService.build_export_key(syllabus, getattr(syllabus, 'template', None))
        cached_bytes = DocxCacheService.get_docx_bytes(cache_key)
        if cached_bytes is not None:
            return cached_bytes, "HIT"

        full_syllabus = self._load_full_syllabus(syllabus.id)
        buffer = self._render_docx(full_syllabus or syllabus)
        docx_bytes = buffer.getvalue()
        DocxCacheService.set_docx_bytes(cache_key, docx_bytes)
        return docx_bytes, "MISS"

    def _export_pdf_response(self, syllabus):
        pdf_key = DocxCacheService.build_pdf_export_key(syllabus, getattr(syllabus, 'template', None))
        filename = f"DeCuong_ChiTiet_{syllabus.id}.pdf"
        cached_pdf = DocxCacheService.get_pdf_bytes(pdf_key)
        if cached_pdf is not None:
            return self._build_file_response(cached_pdf, self.PDF_CONTENT_TYPE, filename, "X-Pdf-Cache", "HIT")

        docx_bytes, _ = self._get_or_render_docx_bytes(syllabus)
        pdf_bytes = PdfConverterService.convert_docx_to_pdf(
            docx_bytes, filename=f"DeCuong_ChiTiet_{syllabus.id}.docx"
        )
        DocxCacheService.set_pdf_bytes(pdf_key, pdf_bytes)
        return self._build_file_response(pdf_bytes, self.PDF_CONTENT_TYPE, filename, "X-Pdf-Cache", "MISS")

    def get(self, request, syllabus_id):
        file_type = (request.query_params.get("file_type") or "docx").strip().lower()
        if file_type not in self.SUPPORTED_FILE_TYPES:
            return Response(
                {"err_msg": "Định dạng xuất không hợp lệ (chỉ hỗ trợ docx hoặc pdf)."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        syllabus = Syllabus.objects.select_related('template', 'lecturer__user').filter(id=syllabus_id).first()
        if not syllabus:
            return Response({"err_msg": "Không tìm thấy đề cương."}, status=status.HTTP_404_NOT_FOUND)

        if not self._can_export_syllabus(request.user, syllabus):
            return Response(
                {"err_msg": "Bạn không có quyền xuất tệp đề cương này."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if not syllabus.is_approved:
            return Response(
                {"err_msg": "Đề cương chưa được Lãnh đạo Khoa phê duyệt. Không thể xuất tệp ban hành chính thức."},
                status=status.HTTP_409_CONFLICT,
            )

        try:
            if file_type == "pdf":
                return self._export_pdf_response(syllabus)
            docx_bytes, cache_status = self._get_or_render_docx_bytes(syllabus)
            return self._build_file_response(
                docx_bytes,
                self.DOCX_CONTENT_TYPE,
                f"DeCuong_ChiTiet_{syllabus_id}.docx",
                "X-Docx-Cache",
                cache_status,
            )
        except PdfConversionError as err:
            return Response({"err_msg": str(err)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except Exception as e:
            return Response(
                {"err_msg": f"Đã xảy ra lỗi khi xuất tệp: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @staticmethod
    def _render_docx(syllabus):
        template = getattr(syllabus, 'template', None)
        if not template:
            raise ValueError("Đề cương chưa gắn với đề cương mẫu.")
        if not template.blocks.filter(is_active=True).exists():
            from services.template.template_block_sync_service import TemplateBlockSyncService
            TemplateBlockSyncService.sync_blocks_for_template(template)
        renderer = ShellDocxRenderer()
        return renderer.render(template=template, syllabus=syllabus)
