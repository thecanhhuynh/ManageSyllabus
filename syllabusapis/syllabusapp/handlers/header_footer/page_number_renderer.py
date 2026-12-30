from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

PAGE_ALIGN_MAP = {
    "left": WD_ALIGN_PARAGRAPH.LEFT,
    "center": WD_ALIGN_PARAGRAPH.CENTER,
    "right": WD_ALIGN_PARAGRAPH.RIGHT,
}


class PageNumberRenderer:

    @staticmethod
    def resolve_config(hf_config: dict | None = None) -> dict:
        defaults = {
            "enabled": True,
            "position": "footer",
            "alignment": "center",
            "format": "page_of_total",
            "hide_on_first_page": False,
        }
        if not isinstance(hf_config, dict):
            return defaults
        raw = hf_config.get("page_number")
        if not isinstance(raw, dict):
            footer = hf_config.get("footer")
            raw = footer.get("page_number") if isinstance(footer, dict) else None
        if not isinstance(raw, dict):
            return defaults

        merged = dict(defaults)
        if isinstance(raw.get("enabled"), bool):
            merged["enabled"] = raw["enabled"]
        if str(raw.get("position") or "").lower() in ("header", "footer"):
            merged["position"] = str(raw["position"]).lower()
        if str(raw.get("alignment") or "").lower() in PAGE_ALIGN_MAP:
            merged["alignment"] = str(raw["alignment"]).lower()
        if str(raw.get("format") or "").lower() in ("plain", "page_of_total"):
            merged["format"] = str(raw["format"]).lower()
        if isinstance(raw.get("hide_on_first_page"), bool):
            merged["hide_on_first_page"] = raw["hide_on_first_page"]
        return merged

    @staticmethod
    def append_word_field(paragraph, field_name: str, placeholder: str = "1") -> None:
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

    @staticmethod
    def _clear_part(part) -> None:
        part.is_linked_to_previous = False
        el = part._element
        for child in list(el):
            el.remove(child)

    @classmethod
    def populate_container(
        cls,
        part,
        page_num: int = 1,
        total_pages: int = 1,
        alignment: str = "center",
        fmt: str = "page_of_total",
    ) -> None:
        cls._clear_part(part)
        p = part.add_paragraph()
        p.paragraph_format.alignment = PAGE_ALIGN_MAP.get(alignment, WD_ALIGN_PARAGRAPH.CENTER)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)

        if fmt == "plain":
            cls.append_word_field(p, "PAGE", str(page_num))
            return

        prefix_run = p.add_run("Trang ")
        prefix_run.font.name = "Times New Roman"
        prefix_run.font.size = Pt(11)

        cls.append_word_field(p, "PAGE", str(page_num))

        sep_run = p.add_run(" / ")
        sep_run.font.name = "Times New Roman"
        sep_run.font.size = Pt(11)

        cls.append_word_field(p, "NUMPAGES", str(total_pages))

    @classmethod
    def populate_footer(cls, footer, page_num: int = 1, total_pages: int = 1) -> None:
        cls.populate_container(footer, page_num=page_num, total_pages=total_pages)

    @classmethod
    def render(cls, doc: Document, hf_config: dict | None = None) -> None:
        sections = getattr(doc, "sections", None)
        if not sections:
            return
        cfg = cls.resolve_config(hf_config)
        if not cfg["enabled"]:
            return

        total_pages = len(sections)
        use_header = cfg["position"] == "header"
        hide_first = cfg["hide_on_first_page"]

        for idx, sec in enumerate(sections, start=1):
            if idx == 1:
                sec.different_first_page_header_footer = hide_first
                if hide_first:
                    cls._clear_part(sec.first_page_header)
                    cls._clear_part(sec.first_page_footer)
            else:
                sec.different_first_page_header_footer = False

            target = sec.header if use_header else sec.footer
            cls.populate_container(
                target,
                page_num=idx,
                total_pages=total_pages,
                alignment=cfg["alignment"],
                fmt=cfg["format"],
            )
