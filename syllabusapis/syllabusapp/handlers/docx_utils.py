from lxml import etree

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


class ReferenceCode:
    CREDIT = "credit"
    LECTURER_INFO = "lecturer_info"
    REQUIREMENT_SUBJECT = "requirement_subject"
    OBJECTIVE_OUTCOMES = "objective_outcomes"
    COURSE_LEARNING_OUTCOMES = "course_learning_outcomes"
    CLO_PLO_MATRIX = "clo_plo_matrix"
    LEARNING_MATERIAL = "learning_material"
    ASSESSMENT_METHOD = "assessment_method"
    TEACHING_SESSIONS = "teaching_sessions"


def wtag(name: str) -> str:
    return f"{{{W_NS}}}{name}"


def get_or_add_xml(parent, tag_name: str, insert_first: bool = False):
    tag = wtag(tag_name)
    existing = parent.find(tag)
    if existing is not None:
        return existing
    if insert_first:
        el = etree.Element(tag)
        parent.insert(0, el)
        return el
    return etree.SubElement(parent, tag)


def set_cell_bold_text(cell, text: str) -> None:
    cell.text = text
    for paragraph in cell.paragraphs:
        for run in paragraph.runs:
            run.font.bold = True
