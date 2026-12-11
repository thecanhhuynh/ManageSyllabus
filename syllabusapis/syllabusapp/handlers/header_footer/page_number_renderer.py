"""Renderer chèn trường động số trang (Trang X / Y) vào footer các section DOCX."""
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt


class PageNumberRenderer:
    """Tạo trường OOXML PAGE/NUMPAGES căn giữa ở chân mỗi section."""

    @staticmethod
    def append_word_field(paragraph, field_name: str, placeholder: str = "1") -> None:
        """Chèn trường động Word (như PAGE, NUMPAGES) vào cuối đoạn văn."""
        run_begin = paragraph.add_run()
        run_begin.font.name = "Times New Roman"
        run_begin.font.size = Pt(11)
        fld_begin = OxmlElement("w:fldChar")
        fld_begin.set(qn("w:fldCharType"), "begin")
        run_begin._element.append(fld_begin)

        run_instr = paragraph.add_run()
        instr = OxmlElement("w:instrText")
        instr.set(qn("xml:space"), "preserve")
        instr.text = f" {field_name} "
        run_instr._element.append(instr)

        run_sep = paragraph.add_run()
        fld_sep = OxmlElement("w:fldChar")
        fld_sep.set(qn("w:fldCharType"), "separate")
        run_sep._element.append(fld_sep)

        run_val = paragraph.add_run(placeholder)
        run_val.font.name = "Times New Roman"
        run_val.font.size = Pt(11)

        run_end = paragraph.add_run()
        fld_end = OxmlElement("w:fldChar")
        fld_end.set(qn("w:fldCharType"), "end")
        run_end._element.append(fld_end)

    @classmethod
    def populate_footer(cls, footer, page_num: int = 1, total_pages: int = 1) -> None:
        """Xóa footer cũ và chèn số trang dạng Trang X / Y vào footer."""
        footer.is_linked_to_previous = False
        el = footer._element
        for child in list(el):
            el.remove(child)
        p = footer.add_paragraph()
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)

        prefix_run = p.add_run("Trang ")
        prefix_run.font.name = "Times New Roman"
        prefix_run.font.size = Pt(11)

        cls.append_word_field(p, "PAGE", str(page_num))

        sep_run = p.add_run(" / ")
        sep_run.font.name = "Times New Roman"
        sep_run.font.size = Pt(11)

        cls.append_word_field(p, "NUMPAGES", str(total_pages))

    @classmethod
    def render(cls, doc: Document) -> None:
        """Thêm đánh dấu số trang (Trang X / Y) vào footer cuối mỗi trang cho tất cả section."""
        sections = getattr(doc, "sections", None)
        if not sections:
            return
        total_pages = len(sections)
        for idx, sec in enumerate(sections, start=1):
            cls.populate_footer(sec.footer, page_num=idx, total_pages=total_pages)
