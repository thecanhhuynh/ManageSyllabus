"""Serializers danh mục đào tạo (Khoa, Tín chỉ, Môn học, Ngành, CTĐT, Thuộc tính)."""
from rest_framework import serializers
from syllabuses.models import (
    AttributeGroup,
    AttributeValue,
    Credit,
    Faculty,
    Major,
    Subject,
    TrainingProgram,
)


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
