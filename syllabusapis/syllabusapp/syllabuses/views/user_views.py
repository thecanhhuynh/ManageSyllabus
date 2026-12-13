"""Views quản lý tài khoản, giảng viên và xác thực OAuth2."""
import logging

from django.http import JsonResponse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from django_filters.rest_framework import DjangoFilterBackend
from oauth2_provider.views import TokenView
from rest_framework import (
    mixins,
    parsers,
    permissions,
    status,
    viewsets,
)
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from services.user_service import UserService
from syllabuses import perms
from syllabuses.filters import (
    LecturerFilter,
    UserFilter,
)
from syllabuses.models import (
    Lecturer,
    User,
)
from syllabuses.paginators import (
    LecturerPagination,
    UserPaginator,
)
from syllabuses.serializer import (
    LecturerBasicSerializer,
    UserDetailSerializer,
    UserSerializer,
)
from syllabuses.throttles import AuthIntervalThrottle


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
            return Response(status=status.HTTP_204_NO_CONTENT)

        image_data = request.data.get('signature_image') or request.FILES.get('signature_image')
        from services.signature_service import SignatureService
        resolved = SignatureService.process_signature_image(image_data)
        if not resolved:
            return Response({'err_msg': 'Dữ liệu chữ ký không hợp lệ.'}, status=status.HTTP_400_BAD_REQUEST)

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
                {"err_msg": "Admin không thể tự vô hiệu hóa tài khoản của chính mình."},
                status=status.HTTP_403_FORBIDDEN
            )

        instance.is_active = False
        instance.active = False
        instance.save(update_fields=['is_active', 'active'])
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['post'], url_path='activate', permission_classes=[perms.IsAdmin])
    def activate(self, request, pk=None):
        """Kích hoạt lại tài khoản người dùng đã bị vô hiệu hóa."""
        instance = self.get_object()
        instance.is_active = True
        instance.active = True
        instance.save(update_fields=['is_active', 'active'])
        return Response(
            {"msg": "Kích hoạt tài khoản thành công."},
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
                {"err_msg": "Vui lòng cung cấp mật khẩu cũ và mật khẩu mới."},
                status=status.HTTP_400_BAD_REQUEST
            )
        if not user.check_password(old_password):
            return Response(
                {"err_msg": "Mật khẩu hiện tại không chính xác."},
                status=status.HTTP_400_BAD_REQUEST
            )
        if old_password == new_password:
            return Response(
                {"err_msg": "Mật khẩu mới không được trùng với mật khẩu hiện tại."},
                status=status.HTTP_400_BAD_REQUEST
            )

        from django.contrib.auth.password_validation import validate_password
        try:
            validate_password(new_password, user=user)
        except Exception as e:
            msg = list(e.messages)[0] if hasattr(e, 'messages') and e.messages else str(e)
            return Response({"err_msg": msg}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(new_password)
        user.save()
        return Response({"msg": "Đổi mật khẩu thành công."}, status=status.HTTP_200_OK)


class LecturerView(viewsets.ReadOnlyModelViewSet):
    queryset = Lecturer.objects.select_related('user', 'faculty').filter(user__is_active=True)
    serializer_class = LecturerBasicSerializer
    pagination_class = LecturerPagination
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_class = LecturerFilter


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
                    "error_description": "Tên đăng nhập không được để trống hoặc chỉ chứa khoảng trắng.",
                    "err_msg": "Tên đăng nhập không được để trống hoặc chỉ chứa khoảng trắng.",
                }, status=400)

            if len(clean_username) < 3:
                return JsonResponse({
                    "error": "invalid_request",
                    "error_description": "Tên đăng nhập phải có ít nhất 3 ký tự.",
                    "err_msg": "Tên đăng nhập phải có ít nhất 3 ký tự.",
                }, status=400)

            if not password:
                return JsonResponse({
                    "error": "invalid_request",
                    "error_description": "Mật khẩu không được để trống.",
                    "err_msg": "Mật khẩu không được để trống.",
                }, status=400)

            request.POST._mutable = True
            request.POST['username'] = clean_username
            request.POST._mutable = False

        response = super().post(request, *args, **kwargs)
        if response.status_code == 200 and grant_type == "password" and clean_username:
            User.objects.filter(username=clean_username).update(last_login=timezone.now())
        return response
