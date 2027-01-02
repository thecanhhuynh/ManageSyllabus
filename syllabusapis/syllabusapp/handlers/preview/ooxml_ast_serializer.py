from lxml import etree

from handlers.docx_utils import wtag


class OoxmlAstSerializer:

    @classmethod
    def serialize_body(cls, body_elem: etree._Element) -> list[dict]:
        elements = []
        for child in body_elem:
            tag = etree.QName(child.tag).localname
            if tag == "p":
                if cls._is_empty_section_break_para(child):
                    continue
                elements.append(cls.serialize_paragraph(child))
            elif tag == "tbl":
                elements.append(cls.serialize_table(child))
        return elements

    @staticmethod
    def _is_empty_section_break_para(p_elem: etree._Element) -> bool:
        p_pr = p_elem.find(wtag("pPr"))
        if p_pr is None or p_pr.find(wtag("sectPr")) is None:
            return False
        text = "".join(t.text or "" for t in p_elem.findall(f".//{wtag('t')}")).strip()
        return text == ""

    @classmethod
    def serialize_paragraph(cls, p_elem: etree._Element) -> dict:
        pPr = p_elem.find(wtag("pPr"))
        alignment = cls.extract_alignment(pPr)
        line_spacing, space_before, space_after = cls.extract_spacing(pPr)
        indent_left = cls.extract_indent_left(pPr)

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
            "indent_left_pt": indent_left,
            "runs": runs,
        }

    @staticmethod
    def extract_indent_left(pPr: etree._Element | None) -> float:
        if pPr is None:
            return 0.0
        ind = pPr.find(wtag("ind"))
        if ind is None:
            return 0.0
        left_val = ind.get(wtag("left"))
        if left_val and left_val.isdigit():
            return round(int(left_val) / 20, 1)
        return 0.0

    @staticmethod
    def extract_alignment(pPr: etree._Element | None) -> str:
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
        parts = []
        for child in r_elem:
            local = etree.QName(child.tag).localname
            if local == "t":
                parts.append(child.text or "")
            elif local == "br":
                parts.append("\n")
            elif local == "tab":
                parts.append("\t")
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
        rFonts = rPr.find(wtag("rFonts"))
        if rFonts is None:
            return None
        return rFonts.get(wtag("ascii")) or rFonts.get(wtag("hAnsi")) or rFonts.get(wtag("cs"))

    @staticmethod
    def _is_borderless_table_elem(tbl_elem: etree._Element) -> bool:
        tbl_borders = tbl_elem.find(f"{wtag('tblPr')}/{wtag('tblBorders')}")
        if tbl_borders is None:
            return False
        sides = ("top", "left", "bottom", "right")
        vals = [
            (tbl_borders.find(wtag(side)).get(wtag("val"), "") if tbl_borders.find(wtag(side)) is not None else "")
            for side in sides
        ]
        return all(v in {"nil", "none"} for v in vals)

    @staticmethod
    def _is_checkbox_rows(rows: list[dict]) -> bool:
        prefixes = (
            "x ", "x\t", "X ", "X\t",
            "☐ ", "☐\t", "□ ", "□\t",
            "☑ ", "☑\t", "☒ ", "☒\t",
            "✓ ", "✓\t", "✔ ", "✔\t",
        )
        for row in rows:
            for cell in row.get("cells") or []:
                txt = (cell.get("text") or "").strip()
                if txt.startswith(prefixes):
                    return True
        return False

    @staticmethod
    def extract_table_indent_left(tbl_elem: etree._Element) -> float:
        tbl_ind = tbl_elem.find(f"{wtag('tblPr')}/{wtag('tblInd')}")
        if tbl_ind is None:
            return 0.0
        raw_w = tbl_ind.get(wtag("w"), "")
        if raw_w and raw_w.isdigit():
            return round(int(raw_w) / 20, 1)
        return 0.0

    @classmethod
    def serialize_table(cls, tbl_elem: etree._Element) -> dict:
        rows = []
        for idx, tr in enumerate(tbl_elem.findall(wtag("tr"))):
            is_header = idx == 0 or tr.find(f".//{wtag('tblHeader')}") is not None
            cells = [cls.serialize_cell(tc, is_header) for tc in tr.findall(wtag("tc"))]
            rows.append({"is_header": is_header, "cells": cells})
        cls.compute_rowspans(rows)
        from handlers.docx_utils import is_legend_cell_text, is_matrix_header_texts

        first_row_texts = [c.get("text", "") for c in rows[0]["cells"]] if rows and rows[0]["cells"] else []
        is_legend = bool(first_row_texts) and is_legend_cell_text(first_row_texts[0])
        is_matrix = is_matrix_header_texts(first_row_texts)
        is_borderless = is_legend or cls._is_borderless_table_elem(tbl_elem)
        is_checkbox = is_borderless and not is_legend and cls._is_checkbox_rows(rows)
        jc_el = tbl_elem.find(f".//{wtag('tblPr')}/{wtag('jc')}")
        tbl_alignment = "CENTER" if (is_matrix or is_legend) else (jc_el.get(wtag("val"), "LEFT").upper() if jc_el is not None else "LEFT")
        indent_left = cls.extract_table_indent_left(tbl_elem)
        if indent_left > 0:
            tbl_alignment = "LEFT"
        return {
            "type": "table",
            "rows": rows,
            "borderless": is_borderless,
            "is_checkbox": is_checkbox,
            "is_legend": is_legend,
            "is_matrix": is_matrix,
            "alignment": tbl_alignment,
            "indent_left_pt": indent_left,
        }

    @staticmethod
    def measure_vertical_span(rows: list[dict], start_row_idx: int, start_col: int) -> int:
        span = 1
        for next_row in rows[start_row_idx + 1:]:
            match = next((c for c in next_row["cells"] if c.get("_grid_col") == start_col), None)
            if not match or not match.get("v_merge_continue"):
                break
            span += 1
        return span

    @classmethod
    def compute_rowspans(cls, rows: list[dict]) -> None:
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
            "underline": first_run.get("underline", False),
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
