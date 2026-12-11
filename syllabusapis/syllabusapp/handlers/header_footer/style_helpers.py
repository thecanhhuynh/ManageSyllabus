"""Helper áp dụng style văn bản dùng chung cho Header và Footer DOCX."""
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

ALIGNMENT_MAP = {
    "LEFT": WD_ALIGN_PARAGRAPH.LEFT,
    "CENTER": WD_ALIGN_PARAGRAPH.CENTER,
    "RIGHT": WD_ALIGN_PARAGRAPH.RIGHT,
    "JUSTIFY": WD_ALIGN_PARAGRAPH.JUSTIFY,
}


def apply_run_color(run, color: str | None) -> None:
    """Thiết lập hoặc xóa màu chữ hex cho một run văn bản."""
    rPr = run._element.get_or_add_rPr()
    color_el = rPr.find(qn("w:color"))
    if not color or str(color).upper() in ("AUTO", "NONE"):
        if color_el is not None:
            rPr.remove(color_el)
        return
    hex_val = str(color).lstrip("#").upper()
    if color_el is None:
        color_el = OxmlElement("w:color")
        rPr.append(color_el)
    color_el.set(qn("w:val"), hex_val)


def apply_line_style(
    paragraph, style: dict | None, default_style: dict | None = None
) -> None:
    """Apply style cho paragraph và run dựa trên schema mới kết hợp fallback cũ."""
    merged = {**(default_style or {}), **(style or {})}
    font_size = (
        merged.get("font_size_pt")
        or merged.get("font_size")
        or default_style.get("font_size_pt", 12)
        if default_style
        else 12
    )
    font_name = merged.get("font_name") or "Times New Roman"
    alignment = str(merged.get("alignment") or "CENTER").upper()

    pf = paragraph.paragraph_format
    pf.alignment = ALIGNMENT_MAP.get(alignment, WD_ALIGN_PARAGRAPH.CENTER)

    space_before = merged.get("space_before_pt")
    space_after = merged.get("space_after_pt")
    if space_before is not None:
        pf.space_before = Pt(float(space_before))
    if space_after is not None:
        pf.space_after = Pt(float(space_after))

    for run in paragraph.runs:
        run.font.name = font_name
        run.font.size = Pt(float(font_size))
        run.bold = bool(merged.get("bold", False))
        run.italic = bool(merged.get("italic", False))
        run.underline = bool(merged.get("underline", False))
        apply_run_color(run, merged.get("color"))
