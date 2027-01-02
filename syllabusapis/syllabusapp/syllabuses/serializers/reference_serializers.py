from rest_framework import serializers
from .validators import normalize_and_validate_unique
from syllabuses.models import (
    Assessment,
    CloPloAssociation,
    CourseLearningOutcome,
    CourseObjective,
    LearningMaterial,
    Method,
    ProgrammeLearningOutcome,
    RequirementSubject,
    ScheduleGroup,
    SyllabusLearningMaterial,
    TeachingSession,
    TeachingSessionActivity,
    TypeAssessment,
    TypeLearningMaterial,
    TypeRequirement,
)


class TypeRequirementSerializer(serializers.ModelSerializer):
    class Meta:
        model = TypeRequirement
        fields = ['id', 'name']


class RequirementSubjectSerializer(serializers.ModelSerializer):
    subject_id = serializers.CharField(source='require_subject.id', read_only=True)
    subject_name = serializers.CharField(source='require_subject.name', read_only=True)
    requirement_type = TypeRequirementSerializer(source='type_requirement', read_only=True)
    subject_code = serializers.CharField(source='require_subject.code', read_only=True)

    class Meta:
        model = RequirementSubject
        fields = ['subject_id', 'subject_name', 'requirement_type', 'subject_code']


class ProgrammeLearningOutcomeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProgrammeLearningOutcome
        fields = ['id', 'name', 'description']

    def validate_name(self, value):
        return normalize_and_validate_unique(
            ProgrammeLearningOutcome,
            "name",
            value,
            "Chuẩn đầu ra CTĐT (PLO)",
            instance=self.instance,
        )


class CourseObjectiveSerializer(serializers.ModelSerializer):
    programme_learning_outcomes = ProgrammeLearningOutcomeSerializer(many=True, read_only=True)

    class Meta:
        model = CourseObjective
        fields = ['id', 'content', 'programme_learning_outcomes']


class CloPloAssociationSerializer(serializers.ModelSerializer):
    plo_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = CloPloAssociation
        fields = ['plo_id', 'rating']


class CourseLearningOutcomeSerializer(serializers.ModelSerializer):
    plos = CloPloAssociationSerializer(source='plo_association', many=True, read_only=True)

    class Meta:
        model = CourseLearningOutcome
        fields = ['id', 'content', 'position', 'plos']


class COwithCLOSerializer(serializers.ModelSerializer):
    clos = CourseLearningOutcomeSerializer(source='course_learning_outcomes', many=True, read_only=True)

    class Meta:
        model = CourseObjective
        fields = ['id', 'position', 'clos']


class TypeLearningMaterialSerializer(serializers.ModelSerializer):
    class Meta:
        model = TypeLearningMaterial
        fields = ['id', 'name']


class LearningMaterialSerializer(serializers.ModelSerializer):
    class Meta:
        model = LearningMaterial
        fields = ['id', 'name']


class SyllabusLearningMaterialSerializer(serializers.ModelSerializer):
    type_material = TypeLearningMaterialSerializer(read_only=True)
    id = serializers.IntegerField(source='learning_material.id', read_only=True)
    name = serializers.CharField(source='learning_material.name', read_only=True)

    class Meta:
        model = SyllabusLearningMaterial
        fields = ['id', 'name', 'type_material']


class TypeAssessmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = TypeAssessment
        fields = ['id', 'name']


class MethodAssessmentSerializer(serializers.ModelSerializer):
    course_learning_outcomes = CourseLearningOutcomeSerializer(many=True, read_only=True)

    class Meta:
        model = Method
        fields = ['id', 'name', 'time', 'weight', 'course_learning_outcomes']


class AssessmentSerializer(serializers.ModelSerializer):
    type_assessment = TypeAssessmentSerializer(read_only=True)
    assessment_methods = MethodAssessmentSerializer(many=True, read_only=True)

    class Meta:
        model = Assessment
        fields = ['id', 'type_assessment', 'assessment_methods']


class ScheduleGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScheduleGroup
        fields = ['id', 'name']


class CourseLearningOutcomeBasicSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourseLearningOutcome
        fields = ['id']


class AssessmentBasicSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='type_assessment.name', read_only=True)

    class Meta:
        model = Assessment
        fields = ['id', 'name']


class LearningMaterialBasicSerializer(serializers.ModelSerializer):
    class Meta:
        model = LearningMaterial
        fields = ['id', 'name']


class TeachingSessionActivitySerializer(serializers.ModelSerializer):
    class Meta:
        model = TeachingSessionActivity
        fields = ['id', 'name', 'content', 'hours', 'position']


class TeachingSessionSerializer(serializers.ModelSerializer):
    schedule_group = ScheduleGroupSerializer(read_only=True)
    course_learning_outcomes = CourseLearningOutcomeBasicSerializer(many=True, read_only=True)
    assessments = AssessmentBasicSerializer(many=True, read_only=True)
    learning_materials = LearningMaterialBasicSerializer(many=True, read_only=True)
    session_activities = TeachingSessionActivitySerializer(source='activities', many=True, read_only=True)

    class Meta:
        model = TeachingSession
        fields = ['id', 'session_no', 'content', 'session_activities',
                  'course_learning_outcomes', 'assessments', 'learning_materials', 'schedule_group']
