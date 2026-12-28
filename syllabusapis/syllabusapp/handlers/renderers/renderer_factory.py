from handlers.renderers.simple import (
    TextSubRenderer,
    SelectionSubRenderer,
    CreditSubRenderer,
    LecturerSubRenderer,
    TableSubRenderer,
)
from handlers.renderers.complex import (
    RequirementSubRenderer,
    ObjectiveSubRenderer,
    CLOSubRenderer,
    CLOPLOMatrixSubRenderer,
    MaterialSubRenderer,
    AssessmentSubRenderer,
    ScheduleSubRenderer,
)


class SubRendererFactory:

    _RENDERERS = [
        TextSubRenderer(),
        SelectionSubRenderer(),
        CreditSubRenderer(),
        LecturerSubRenderer(),
        TableSubRenderer(),
        RequirementSubRenderer(),
        ObjectiveSubRenderer(),
        CLOSubRenderer(),
        CLOPLOMatrixSubRenderer(),
        MaterialSubRenderer(),
        AssessmentSubRenderer(),
        ScheduleSubRenderer(),
    ]

    @classmethod
    def get_renderers(cls, sub_section: dict) -> list:
        if not isinstance(sub_section, dict):
            return []
        return [r for r in cls._RENDERERS if r.can_render(sub_section)]
