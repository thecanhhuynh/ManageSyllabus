"""Tuần tự hóa phần tử OOXML (<w:p>, <w:r>, <w:tbl>, <w:tc>) sang JSON AST cho Live Preview."""
from lxml import etree

from handlers.docx_utils import wtag


class OoxmlAstSerializer:
    """Chuyển đổi body XML của python-docx sang cấu trúc JSON gồm paragraphs và tables."""

    @classmethod
    def serialize_body(cls, body_elem: etree._Element) -> list[dict]:
        """Chuyển các phần tử đoạn văn và bảng trong body XML sang list."""
        elements = []
        for child in body_elem:
            tag = etree.QName(child.tag).localname
            if tag == "p":
                elements.append(cls.serialize_paragraph(child))
            elif tag == "tbl":
                elements.append(cls.serialize_table(child))
        return elements

    @classmethod
    def serialize_paragraph(cls, p_elem: etree._Element) -> dict:
        """Tuần tự hóa phần tử w:p sang dict gồm căn lề, giãn dòng và runs."""
        pPr = p_elem.find(wtag("pPr"))
        alignment = cls.extract_alignment(pPr)
        line_spacing, space_before, space_after = cls.extract_spacing(pPr)

        runs = [cls.serialize_run(r) for r in p_elem.findall(wtag("r"))]
        full_text = "".join(r.get("text", "") for r in runs)
        if "ma trận tích hợp" in full_text.lower():
            alignment = "CENTER"
        return {
            "type": "paragraph",
            "alignment": alignment,
            "line_spacing": line_spacing,
            "space_before_pt": space_before,
            "space_after_pt": space_after,
            "runs": runs,
        }

    @staticmethod
    def extract_alignment(pPr: etree._Element | None) -> str:
        """Trích xuất giá trị căn lề văn bản từ phần tử w:pPr."""
        if pPr is None:
            return "LEFT"
        jc = pPr.find(wtag("jc"))
        if jc is None:
            return "LEFT"
        val = jc.get(wtag("val"), "").lower()
        if val in {"both", "justify"}:
            return "JUSTIFY"
        if val == "center":
            return "CENTER"
        if val == "right":
            return "RIGHT"
        return "LEFT"

    @staticmethod
    def extract_spacing(pPr: etree._Element | None) -> tuple[float, float, float]:
        """Extract spacing từ pPr. Fallback theo Word Normal mặc định (1.0, 0, 0)."""
        if pPr is None:
            return 1.0, 0.0, 0.0
        spacing = pPr.find(wtag("spacing"))
        if spacing is None:
            return 1.0, 0.0, 0.0

        line_val = spacing.get(wtag("line"))
        before_val = spacing.get(wtag("before"))
        after_val = spacing.get(wtag("after"))

        line = round(int(line_val) / 240, 2) if line_val and line_val.isdigit() else 1.0
        before = round(int(before_val) / 20, 1) if before_val and before_val.isdigit() else 0.0
        after = round(int(after_val) / 20, 1) if after_val and after_val.isdigit() else 0.0
        return line, before, after

    @classmethod
    def serialize_run(cls, r_elem: etree._Element) -> dict:
        """Tuần tự hóa phần tử w:r sang dict chứa nội dung và style chữ."""
        parts = []
        for child in r_elem:
            local = etree.QName(child.tag).localname
            if local == "t":
                parts.append(child.text or "")
            elif local == "br":
                parts.append("\n")
        text = "".join(parts) if parts else "".join(t.text or "" for t in r_elem.findall(wtag("t")))
        rPr = r_elem.find(wtag("rPr"))
        if rPr is None:
            return {
                "text": text, "font_name": None, "font_size_pt": None,
                "bold": False, "italic": False, "underline": False, "color": None,
            }

        font_name = cls.extract_font(rPr)
        sz_el = rPr.find(wtag("sz"))
        font_size_pt = int(sz_el.get(wtag("val"))) / 2 if sz_el is not None and sz_el.get(wtag("val"), "").isdigit() else None

        bold = rPr.find(wtag("b")) is not None and rPr.find(wtag("b")).get(wtag("val")) not in {"0", "false"}
        italic = rPr.find(wtag("i")) is not None and rPr.find(wtag("i")).get(wtag("val")) not in {"0", "false"}
        underline = rPr.find(wtag("u")) is not None and rPr.find(wtag("u")).get(wtag("val")) not in {"none", "0"}

        color_el = rPr.find(wtag("color"))
        color = None
        if color_el is not None:
            val = color_el.get(wtag("val"))
            if val and val.lower() != "auto":
                color = f"#{val}"

        return {
            "text": text,
            "font_name": font_name,
            "font_size_pt": font_size_pt,
            "bold": bold,
            "italic": italic,
            "underline": underline,
            "color": color,
        }

    @staticmethod
    def extract_font(rPr: etree._Element) -> str | None:
        """Trích xuất tên font ưu tiên từ phần tử w:rFonts trong w:rPr."""
        rFonts = rPr.find(wtag("rFonts"))
        if rFonts is None:
            return None
        return rFonts.get(wtag("ascii")) or rFonts.get(wtag("hAnsi")) or rFonts.get(wtag("cs"))

    @classmethod
    def serialize_table(cls, tbl_elem: etree._Element) -> dict:
        """Tuần tự hóa phần tử w:tbl sang dict gồm các hàng, ô và cờ loại."""
        rows = []
        for idx, tr in enumerate(tbl_elem.findall(wtag("tr"))):
            is_header = idx == 0 or tr.find(f".//{wtag('tblHeader')}") is not None
            cells = [cls.serialize_cell(tc, is_header) for tc in tr.findall(wtag("tc"))]
            rows.append({"is_header": is_header, "cells": cells})
        cls.compute_rowspans(rows)
        first_cell_text = rows[0]["cells"][0].get("text", "") if rows and rows[0]["cells"] else ""
        is_legend = "không đáp ứng" in first_cell_text.lower()
        is_matrix = bool(
            rows
            and rows[0]["cells"]
            and "clos" in first_cell_text.strip().lower()
            and any("plo" in c.get("text", "").lower() for c in rows[0]["cells"][1:])
        )
        jc_el = tbl_elem.find(f".//{wtag('tblPr')}/{wtag('jc')}")
        tbl_alignment = "CENTER" if (is_matrix or is_legend) else (jc_el.get(wtag("val"), "LEFT").upper() if jc_el is not None else "LEFT")
        return {
            "type": "table",
            "rows": rows,
            "borderless": is_legend,
            "is_legend": is_legend,
            "is_matrix": is_matrix,
            "alignment": tbl_alignment,
        }

    @staticmethod
    def measure_vertical_span(rows: list[dict], start_row_idx: int, start_col: int) -> int:
        """Đếm số hàng liên tiếp phía dưới tiếp nối vMerge tại cùng cột lưới."""
        span = 1
        for next_row in rows[start_row_idx + 1:]:
            match = next((c for c in next_row["cells"] if c.get("_grid_col") == start_col), None)
            if not match or not match.get("v_merge_continue"):
                break
            span += 1
        return span

    @classmethod
    def compute_rowspans(cls, rows: list[dict]) -> None:
        """Tính toán rowspan và vị trí cột lưới cho các ô gộp dọc."""
        if not rows:
            return
        for r in rows:
            col_pos = 0
            for cell in r["cells"]:
                cell["_grid_col"] = col_pos
                col_pos += cell.get("colspan", 1)
        for i, row in enumerate(rows):
            for cell in row["cells"]:
                if cell.get("v_merge_continue"):
                    continue
                cell["rowspan"] = cls.measure_vertical_span(rows, i, cell["_grid_col"])
        for r in rows:
            for cell in r["cells"]:
                cell["grid_col"] = cell.pop("_grid_col", 0)

    @classmethod
    def serialize_cell(cls, tc_elem: etree._Element, is_header: bool) -> dict:
        """Tuần tự hóa ô bảng w:tc gồm đoạn văn, nền, bảng lồng và gộp ô."""
        paragraphs = [cls.serialize_paragraph(p) for p in tc_elem.findall(wtag("p"))]
        text = "\n".join(
            "".join(r["text"] for r in p["runs"])
            for p in paragraphs
        ).strip()

        first_run = paragraphs[0]["runs"][0] if paragraphs and paragraphs[0]["runs"] else {}
        alignment = paragraphs[0]["alignment"] if paragraphs else "LEFT"

        shd = tc_elem.find(f".//{wtag('shd')}")
        fill = shd.get(wtag("fill")) if shd is not None else None
        bg_color = f"#{fill}" if fill and fill.lower() not in {"auto", "none", "ffffff"} else None

        nested_tbl = tc_elem.find(wtag("tbl"))
        nested_table = cls.serialize_table(nested_tbl) if nested_tbl is not None else None

        tcPr = tc_elem.find(wtag("tcPr"))
        v_merge_continue = False
        colspan = 1
        if tcPr is not None:
            vmerge = tcPr.find(wtag("vMerge"))
            if vmerge is not None and vmerge.get(wtag("val"), "continue") != "restart":
                v_merge_continue = True
            grid_span = tcPr.find(wtag("gridSpan"))
            if grid_span is not None:
                span_val = grid_span.get(wtag("val"), "")
                if span_val.isdigit():
                    colspan = int(span_val)

        first_para = paragraphs[0] if paragraphs else {}
        return {
            "text": text,
            "paragraphs": paragraphs,
            "bold": first_run.get("bold", is_header),
            "italic": first_run.get("italic", False),
            "alignment": alignment,
            "font_name": first_run.get("font_name"),
            "font_size_pt": first_run.get("font_size_pt"),
            "color": first_run.get("color"),
            "bg_color": bg_color,
            "nested_table": nested_table,
            "rowspan": 1,
            "colspan": colspan,
            "v_merge_continue": v_merge_continue,
            "line_spacing": first_para.get("line_spacing"),
            "space_before_pt": first_para.get("space_before_pt"),
            "space_after_pt": first_para.get("space_after_pt"),
        }
