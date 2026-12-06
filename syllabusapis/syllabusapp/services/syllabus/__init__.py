"""Package services/syllabus/ chứa các Strategy cập nhật dữ liệu reference của Syllabus."""
from .reference_updaters import (
    REFERENCE_UPDATERS,
    AssessmentReferenceUpdater,
    CourseLearningOutcomesReferenceUpdater,
    CreditReferenceUpdater,
    LearningMaterialReferenceUpdater,
    ObjectiveOutcomesReferenceUpdater,
    ReferenceUpdater,
    RequirementSubjectReferenceUpdater,
    TeachingScheduleReferenceUpdater,
)

__all__ = [
    "ReferenceUpdater",
    "CreditReferenceUpdater",
    "RequirementSubjectReferenceUpdater",
    "ObjectiveOutcomesReferenceUpdater",
    "CourseLearningOutcomesReferenceUpdater",
    "LearningMaterialReferenceUpdater",
    "AssessmentReferenceUpdater",
    "TeachingScheduleReferenceUpdater",
    "REFERENCE_UPDATERS",
]
