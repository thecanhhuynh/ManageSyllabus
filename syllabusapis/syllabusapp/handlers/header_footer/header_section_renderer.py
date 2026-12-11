"""Renderer khối Header đầu trang DOCX (logo, khung phụ lục, tiêu ngữ, đường kẻ, tiêu đề)."""
import os
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Inches, Pt

from .style_helpers import ALIGNMENT_MAP, apply_line_style

DEFAULT_HEADER_LINES = [
    ("BỘ GIÁO DỤC VÀ ĐÀO TẠO", False, 12),
    ("MINISTRY OF EDUCATION AND TRAINING", False, 11),
    ("TRƯỜNG ĐẠI HỌC MỞ THÀNH PHỐ HỒ CHÍ MINH", True, 12),
    ("HO CHI MINH CITY OPEN UNIVERSITY", True, 12),
]

DEFAULT_TITLE_LINES = [
    ("ĐỀ CƯƠNG MÔN HỌC", True, 14),
    ("COURSE SPECIFICATION", True, 13),
]


class HeaderSectionRenderer:
    """Render khối Header chuẩn mẫu HCMOU vào phần đầu body DOCX."""

    def render(self, doc: Document, config: dict | None = None) -> None:
        """Render toàn bộ phần đầu trang gồm logo, phụ lục, tiêu ngữ và tiêu đề."""
        cfg = (
            config.get("header")
            if isinstance(config, dict) and "header" in config
            else (config or {})
        )
        self.render_logo(doc, cfg)
        self.render_appendix_box(doc, cfg)
        self.render_main_header_lines(doc, cfg)
        self.render_divider_line(doc)
        self.render_title_lines(doc, cfg)

    @staticmethod
    def resolve_logo_path(logo_url: str) -> str | None:
        """Chuyển đổi đường dẫn logo sang đường dẫn tệp tuyệt đối nếu tồn tại."""
        if not logo_url:
            return None
        if os.path.isabs(logo_url) and os.path.exists(logo_url):
            return logo_url
        try:
            from django.conf import settings

            relative = logo_url.lstrip("/")
            if relative.startswith("media/"):
                relative = relative[6:]
            candidate = os.path.join(settings.MEDIA_ROOT, relative)
            if os.path.exists(candidate):
                return candidate
        except Exception:
            return None
        return None

    @classmethod
    def render_logo(cls, doc: Document, header_config: dict) -> None:
        """Chèn hình ảnh logo vào đầu tài liệu theo kích thước và căn lề."""
        logo_url = header_config.get("logo_url")
        if not logo_url:
            return
        abs_path = cls.resolve_logo_path(logo_url)
        if not abs_path or not os.path.exists(abs_path):
            return

        logo_width_pt = header_config.get("logo_width_pt", 80)
        logo_align = (header_config.get("logo_alignment") or "LEFT").upper()

        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.alignment = ALIGNMENT_MAP.get(logo_align, WD_ALIGN_PARAGRAPH.LEFT)
        pf.space_before = Pt(0)
        pf.space_after = Pt(4)
        p.add_run().add_picture(abs_path, width=Pt(float(logo_width_pt)))

    def render_appendix_box(self, doc: Document, config: dict) -> None:
        """Tạo bảng 2 cột chứa khung phụ lục có viền ở góc trên bên phải."""
        tbl = doc.add_table(rows=1, cols=2)
        tbl.alignment = WD_TABLE_ALIGNMENT.RIGHT
        tbl.autofit = False

        r0 = tbl.rows[0]
        r0.cells[0].width = Inches(4.3)
        r0.cells[1].width = Inches(2.2)

        tc_pr0 = r0.cells[0]._tc.get_or_add_tcPr()
        tc_pr0.append(
            parse_xml(
                f'<w:tcBorders {nsdecls("w")}><w:top w:val="nil"/><w:left w:val="nil"/><w:bottom w:val="nil"/><w:right w:val="nil"/></w:tcBorders>'
            )
        )

        appendix_style = config.get("appendix_style") or {}
        border_val = appendix_style.get("border", "single")
        if border_val == "solid":
            border_val = "single"

        tc_pr1 = r0.cells[1]._tc.get_or_add_tcPr()
        tc_pr1.append(
            parse_xml(
                f'<w:tcBorders {nsdecls("w")}><w:top w:val="{border_val}" w:sz="6" w:space="0" w:color="000000"/><w:left w:val="{border_val}" w:sz="6" w:space="0" w:color="000000"/><w:bottom w:val="{border_val}" w:sz="6" w:space="0" w:color="000000"/><w:right w:val="{border_val}" w:sz="6" w:space="0" w:color="000000"/></w:tcBorders>'
            )
        )

        p = r0.cells[1].paragraphs[0]
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.add_run(self.get_appendix_text(config))
        default_style = {
            "font_name": "Times New Roman",
            "font_size_pt": 12,
            "bold": True,
            "italic": True,
            "alignment": "CENTER",
        }
        apply_line_style(p, appendix_style, default_style)

    @staticmethod
    def get_appendix_text(config: dict) -> str:
        """Lấy nội dung chữ phụ lục từ cấu hình hoặc giá trị mặc định."""
        if config.get("appendix_text"):
            return config["appendix_text"]
        for sec in config.get("sections", []):
            if sec.get("type") == "appendix":
                lines = sec.get("lines", [])
                if lines and lines[0].get("text"):
                    return lines[0]["text"]
        return "Phụ lục 7-Appendix 7"

    def render_main_header_lines(self, doc: Document, config: dict) -> None:
        """Render các dòng tiêu ngữ quốc hiệu và tên trường ở đầu trang."""
        lines = self.get_main_lines_from_config(config)
        if not lines:
            lines = [{"text": t, "style": {"bold": b, "font_size_pt": s}} for t, b, s in DEFAULT_HEADER_LINES]

        for item in lines:
            text = item.get("text", "")
            if not text.strip():
                continue
            p = doc.add_paragraph()
            p.add_run(text)
            default_style = {
                "font_name": "Times New Roman",
                "font_size_pt": 12,
                "alignment": "CENTER",
                "space_before_pt": 0,
                "space_after_pt": 2,
            }
            apply_line_style(p, item.get("style"), default_style)

    def get_main_lines_from_config(self, config: dict) -> list[dict]:
        """Trích xuất danh sách dòng tiêu ngữ chính từ các cấu trúc cấu hình."""
        direct_lines = config.get("main_lines") or config.get("lines")
        if isinstance(direct_lines, list) and direct_lines:
            result = []
            for item in direct_lines:
                if isinstance(item, dict):
                    text = item.get("text", "")
                    style = item.get("style") or {
                        "bold": item.get("bold", False),
                        "font_size_pt": item.get("font_size_pt") or item.get("font_size", 12),
                    }
                    if text:
                        result.append({"text": text, "style": style})
                elif isinstance(item, (list, tuple)) and len(item) >= 3:
                    result.append({"text": item[0], "style": {"bold": item[1], "font_size_pt": item[2]}})
            if result:
                return result

        result = self._extract_lines_from_sections(config)
        return result if result else self._extract_legacy_lines(config)

    @staticmethod
    def _extract_lines_from_sections(config: dict) -> list[dict]:
        """Trích xuất các dòng tiêu ngữ thuộc nhóm main trong sections."""
        result = []
        for sec in config.get("sections", []):
            if sec.get("type") != "main":
                continue
            for line in sec.get("lines", []):
                text = line.get("text", "")
                if text in ("ĐỀ CƯƠNG MÔN HỌC", "COURSE SPECIFICATION"):
                    continue
                result.append({"text": text, "style": line.get("style", {})})
        return result

    @staticmethod
    def _extract_legacy_lines(config: dict) -> list[dict]:
        """Trích xuất dòng tiêu ngữ line1 và line2 theo cấu hình cũ."""
        res = []
        if config.get("line1"):
            res.append({"text": config["line1"], "style": {"bold": False, "font_size_pt": 12}})
        if config.get("line2"):
            res.append({"text": config["line2"], "style": {"bold": True, "font_size_pt": 12}})
        return res

    @staticmethod
    def render_divider_line(doc: Document) -> None:
        """Render đường kẻ ngang phân tách giữa tiêu ngữ và tiêu đề chính."""
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(8)
        run = p.add_run("______________________________")
        run.font.name = "Times New Roman"
        run.font.size = Pt(10)
        run.bold = True

    def render_title_lines(self, doc: Document, config: dict) -> None:
        """Render các dòng tiêu đề chính của đề cương môn học."""
        title_cfg = config.get("title_lines")
        lines = []
        if isinstance(title_cfg, list) and title_cfg:
            for item in title_cfg:
                if isinstance(item, dict):
                    text = item.get("text", "")
                    style = item.get("style") or {
                        "bold": item.get("bold", True),
                        "font_size_pt": item.get("font_size_pt") or item.get("font_size", 14),
                    }
                    if text:
                        lines.append({"text": text, "style": style})
                elif str(item).strip():
                    lines.append({"text": str(item), "style": {"bold": True, "font_size_pt": 14}})
        elif config.get("title"):
            lines.append({"text": config["title"], "style": {"bold": True, "font_size_pt": 14}})

        if not lines:
            lines = [{"text": t, "style": {"bold": b, "font_size_pt": s}} for t, b, s in DEFAULT_TITLE_LINES]

        for item in lines:
            text = item.get("text", "")
            if not text.strip():
                continue
            p = doc.add_paragraph()
            p.add_run(text)
            default_style = {
                "font_name": "Times New Roman",
                "font_size_pt": 14,
                "bold": True,
                "alignment": "CENTER",
                "space_before_pt": 0,
                "space_after_pt": 4,
            }
            apply_line_style(p, item.get("style"), default_style)
