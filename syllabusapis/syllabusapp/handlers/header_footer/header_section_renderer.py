import os
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Inches, Pt

from handlers.docx_utils import wtag
from .style_helpers import ALIGNMENT_MAP, apply_line_style

PRINTABLE_HEADER_WIDTH_DXA = 9331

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

    def render(self, doc: Document, config: dict | None = None) -> None:
        cfg = (
            config.get("header")
            if isinstance(config, dict) and "header" in config
            else (config or {})
        )
        self.render_logo(doc, cfg)
        self.render_appendix_box(doc, cfg)
        self.render_main_header_lines(doc, cfg)
        divider_cfg = self._resolve_divider_config(cfg)
        if divider_cfg:
            self.render_divider_line(doc, divider_cfg)
        title_top_gap = divider_cfg["space_after_pt"] if divider_cfg else 12
        self.render_title_lines(doc, cfg, top_space_pt=title_top_gap)

    @staticmethod
    def _resolve_divider_config(cfg: dict) -> dict | None:
        raw = cfg.get("divider_line")
        if isinstance(raw, dict):
            if not raw.get("enabled"):
                return None
            return {
                "width_percent": max(10, min(100, int(float(raw.get("width_percent", 38))))),
                "size_pt": max(0.25, min(3.0, float(raw.get("size_pt", 0.5)))),
                "space_before_pt": max(0.0, min(36.0, float(raw.get("space_before_pt", 2)))),
                "space_after_pt": max(0.0, min(48.0, float(raw.get("space_after_pt", 12)))),
                "color": str(raw.get("color") or "000000").lstrip("#").upper() or "000000",
            }
        if cfg.get("show_divider_line") is True:
            return {
                "width_percent": 38,
                "size_pt": 0.5,
                "space_before_pt": 2.0,
                "space_after_pt": 12.0,
                "color": "000000",
            }
        return None

    @staticmethod
    def resolve_logo_path(logo_url: str) -> str | None:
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
        if config.get("show_appendix_box") is False:
            return
        appendix_text = self.get_appendix_text(config)
        if not appendix_text:
            return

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
        p.add_run(appendix_text)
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
        if config.get("show_appendix_box") is False:
            return ""
        if "appendix_text" in config:
            return str(config.get("appendix_text") or "").strip()
        for sec in config.get("sections", []):
            if sec.get("type") == "appendix":
                lines = sec.get("lines", [])
                if lines and lines[0].get("text"):
                    return str(lines[0]["text"]).strip()
        return "Phụ lục 7-Appendix 7"

    def render_main_header_lines(self, doc: Document, config: dict) -> None:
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
                "line_spacing": 1.05,
                "space_before_pt": 0,
                "space_after_pt": 0,
            }
            apply_line_style(p, item.get("style"), default_style)

    def get_main_lines_from_config(self, config: dict) -> list[dict]:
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
        res = []
        if config.get("line1"):
            res.append({"text": config["line1"], "style": {"bold": False, "font_size_pt": 12}})
        if config.get("line2"):
            res.append({"text": config["line2"], "style": {"bold": True, "font_size_pt": 12}})
        return res

    @staticmethod
    def _apply_divider_table_props(tbl_pr, width_dxa: int, sz_val: int, color: str) -> None:
        tbl_w = tbl_pr.find(wtag("tblW"))
        if tbl_w is None:
            tbl_pr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{width_dxa}" w:type="dxa"/>'))
        else:
            tbl_w.set(wtag("w"), str(width_dxa))
            tbl_w.set(wtag("type"), "dxa")
        tbl_pr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
        tbl_pr.append(
            parse_xml(
                f'<w:tblBorders {nsdecls("w")}>'
                '<w:top w:val="nil"/><w:left w:val="nil"/>'
                f'<w:bottom w:val="single" w:sz="{sz_val}" w:space="0" w:color="{color}"/>'
                '<w:right w:val="nil"/><w:insideH w:val="nil"/><w:insideV w:val="nil"/>'
                "</w:tblBorders>"
            )
        )
        tbl_pr.append(
            parse_xml(
                f'<w:tblCellMar {nsdecls("w")}>'
                '<w:top w:w="0" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/>'
                '<w:left w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/>'
                "</w:tblCellMar>"
            )
        )

    @classmethod
    def render_divider_line(cls, doc: Document, divider_cfg: dict | None = None) -> None:
        cfg = divider_cfg or {
            "width_percent": 38,
            "size_pt": 0.5,
            "space_before_pt": 2.0,
            "color": "000000",
        }
        width_dxa = max(900, int(round(PRINTABLE_HEADER_WIDTH_DXA * (cfg["width_percent"] / 100.0))))
        sz_val = max(2, int(round(float(cfg["size_pt"]) * 8)))

        tbl = doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        cls._apply_divider_table_props(tbl._tbl.tblPr, width_dxa, sz_val, cfg.get("color", "000000"))

        cell = tbl.rows[0].cells[0]
        cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{width_dxa}" w:type="dxa"/>'))
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(float(cfg.get("space_before_pt", 2.0)))
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        p.add_run("").font.size = Pt(1)

    def render_title_lines(self, doc: Document, config: dict, top_space_pt: float = 12) -> None:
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

        valid_lines = [item for item in lines if (item.get("text") or "").strip()]
        for idx, item in enumerate(valid_lines):
            text = item.get("text", "")
            p = doc.add_paragraph()
            p.add_run(text)
            is_first = idx == 0
            is_last = idx == len(valid_lines) - 1
            default_style = {
                "font_name": "Times New Roman",
                "font_size_pt": 14,
                "bold": True,
                "alignment": "CENTER",
                "line_spacing": 1.05,
                "space_before_pt": top_space_pt if is_first else 0,
                "space_after_pt": 8 if is_last else 1,
            }
            apply_line_style(p, item.get("style"), default_style)
