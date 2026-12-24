"""Package views cho ứng dụng syllabuses, chia theo miền nghiệp vụ."""
from .user_views import (
    UserView,
    LecturerView,
    RegisterView,
    CustomOauth2TokenView,
)
from .notification_views import (
    _authenticate_sse_request,
    NotificationView,
    prometheus_metrics_view,
    sse_sync_stream,
)
from .academic_views import (
    FacultyView,
    SubjectView,
    MajorView,
    TrainingProgramView,
    AttributeGroupView,
    TypeRequirementView,
    ProgrammeLearningOutcomeView,
    LearningMaterialsView,
    TypeLearningMaterialsView,
    ScheduleView,
)
from .syllabus_views import (
    SyllabusView,
    ExportSyllabusDocxView,
)
from .template_views import (
    TemplateSyllabusView,
    TemplateBlockView,
    CustomColumnView,
)

__all__ = [
    "UserView",
    "LecturerView",
    "RegisterView",
    "CustomOauth2TokenView",
    "_authenticate_sse_request",
    "NotificationView",
    "prometheus_metrics_view",
    "sse_sync_stream",
    "FacultyView",
    "SubjectView",
    "MajorView",
    "TrainingProgramView",
    "AttributeGroupView",
    "TypeRequirementView",
    "ProgrammeLearningOutcomeView",
    "LearningMaterialsView",
    "TypeLearningMaterialsView",
    "ScheduleView",
    "SyllabusView",
    "ExportSyllabusDocxView",
    "TemplateSyllabusView",
    "TemplateBlockView",
    "CustomColumnView",
]
