"""Serializers tài khoản người dùng, giảng viên, chữ ký số và thông báo."""
from .academic_serializers import FacultySerializer
from django.db import transaction
from rest_framework import serializers
from syllabuses.models import (
    Faculty,
    Lecturer,
    Notification,
    SyllabusSignature,
    User,
)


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


class LecturerInfoSerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(source='user.first_name', read_only=True)
    last_name = serializers.CharField(source='user.last_name', read_only=True)
    email = serializers.CharField(source='user.email', read_only=True)
    faculty = serializers.CharField(source='faculty.name', read_only=True)

    class Meta:
        model = Lecturer
        fields = ['first_name', 'last_name', 'email', 'room', 'faculty']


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


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['id', 'message', 'redirect_url', 'is_read', 'created_at']
        read_only_fields = ['id', 'message', 'redirect_url', 'created_at']
