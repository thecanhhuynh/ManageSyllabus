import re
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
from .validators import collapse_spaces, normalize_and_validate_unique


class FacultySerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)

    class Meta:
        model = Faculty
        fields = ['id', 'name']
        extra_kwargs = {
            'name': {'validators': []}
        }

    def validate_name(self, value):
        cleaned = collapse_spaces(value)
        if not cleaned:
            raise serializers.ValidationError("Tên khoa không được để trống.")
        if self.parent is not None:
            return cleaned
        return normalize_and_validate_unique(
            Faculty, "name", cleaned, "Khoa", instance=self.instance
        )


class CreditSerializer(serializers.ModelSerializer):
    class Meta:
        model = Credit
        fields = ['id', 'number_theory', 'number_practice', 'hour_self_study']


class SubjectSerializer(serializers.ModelSerializer):
    credit = CreditSerializer(required=True)

    class Meta:
        model = Subject
        fields = ['id', 'name', 'code', 'credit']
        extra_kwargs = {
            'code': {'validators': []},
            'name': {'validators': []},
        }

    def validate_name(self, value):
        return normalize_and_validate_unique(
            Subject, "name", value, "Môn học", instance=self.instance
        )

    def validate_code(self, value):
        cleaned = collapse_spaces(value).upper()
        if not re.match(r'^[A-Z0-9_-]{2,20}$', cleaned):
            raise serializers.ValidationError(
                "Mã môn học chỉ được chứa chữ in hoa, số, dấu gạch nối hoặc gạch dưới (2-20 ký tự)."
            )
        return normalize_and_validate_unique(
            Subject, "code", cleaned, "Mã môn học", instance=self.instance, uppercase=True
        )

    def validate(self, attrs):
        credit_data = attrs.get('credit')
        if credit_data:
            theory = max(0, int(credit_data.get('number_theory', 0)))
            practice = max(0, int(credit_data.get('number_practice', 0)))
            if theory + practice <= 0:
                raise serializers.ValidationError({"credit": "Tổng số tín chỉ lý thuyết và thực hành phải lớn hơn 0."})
        return attrs

    def create(self, validated_data):
        credit_data = validated_data.pop('credit')
        credit_instance = Credit.objects.create(**credit_data)

        subject = Subject.objects.create(credit=credit_instance, **validated_data)
        return subject

    def update(self, instance, validated_data):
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

    def validate_name(self, value):
        cleaned = collapse_spaces(value)
        if not cleaned:
            raise serializers.ValidationError("Tên chuyên ngành không được để trống.")
        if self.parent is not None:
            return cleaned
        return normalize_and_validate_unique(
            Major, "name", cleaned, "Chuyên ngành", instance=self.instance
        )

    def validate_code(self, value):
        cleaned = collapse_spaces(value).upper()
        if not re.match(r'^[A-Z0-9_-]{2,20}$', cleaned):
            raise serializers.ValidationError(
                "Mã chuyên ngành chỉ gồm chữ in hoa, số, gạch nối hoặc gạch dưới (2-20 ký tự)."
            )
        if self.parent is not None:
            return cleaned
        return normalize_and_validate_unique(
            Major, "code", cleaned, "Mã chuyên ngành", instance=self.instance, uppercase=True
        )

    def update(self, instance, validated_data):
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

    def validate_name(self, value):
        return normalize_and_validate_unique(
            TrainingProgram,
            "name",
            value,
            "Chương trình đào tạo",
            instance=self.instance,
        )

    def validate(self, attrs):
        academic_year = attrs.get('academic_year')
        if academic_year is not None:
            if academic_year < 2000 or academic_year > 2100:
                raise serializers.ValidationError({"academic_year": "Năm học phải nằm trong khoảng từ năm 2000 đến 2100."})
        return attrs

    def update(self, instance, validated_data):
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
