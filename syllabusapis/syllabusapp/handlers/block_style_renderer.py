"""
handlers/block_style_renderer.py — Pipeline điều phối render DOCX:
Inject styles, apply formatting/italic/bold, display types, radio symbols, sub-renderers, table shading.
"""

import io
import jinja2
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Pt
from docxtpl import DocxTemplate

from handlers.data_mapper import SyllabusDataMapper
from handlers.docx_utils import wtag
from handlers.renderers import SubRendererFactory
from handlers.styles_xml_injector import StylesXmlInjector
from handlers.table_renderer import render_dynamic_tables

ALIGN_MAP = {
    "LEFT": WD_ALIGN_PARAGRAPH.LEFT,
    "CENTER": WD_ALIGN_PARAGRAPH.CENTER,
    "RIGHT": WD_ALIGN_PARAGRAPH.RIGHT,
    "JUSTIFY": WD_ALIGN_PARAGRAPH.JUSTIFY,
}
ROMAN_HEADING_PREFIXES = (
    "I.", "II.", "III.", "IV.", "V.",
    "VI.", "VII.", "VIII.", "IX.", "X.",
)
HEADER_KEYWORD_RULES = (
    (("BỘ GIÁO DỤC", "MINISTRY OF EDUCATION"), "SYLLABUS_HEADER_LINE_1"),
    (("TRƯỜNG ĐẠI HỌC", "OPEN UNIVERSITY"), "SYLLABUS_HEADER_LINE_2"),
    (("ĐỀ CƯƠNG", "COURSE SPECIFICATION"), "SYLLABUS_TITLE"),
)


class BlockStyleDocxRenderer:
    """Renderer điều phối xử lý theo mô hình Sub-Renderer Pattern."""

    def __init__(self, template_bytes: bytes, block_layout: dict | None = None):
        if not template_bytes:
            raise ValueError("Template bytes không được rỗng.")
        self.template_bytes = template_bytes
        self.block_layout = block_layout or {}

    def _apply_custom_transforms(self, docx_bytes_io: io.BytesIO, ctx: dict | None = None) -> io.BytesIO:
        """Áp dụng căn lề tiêu đề, kiểu hiển thị và ký hiệu lên luồng DOCX."""
        doc = Document(docx_bytes_io)
        self._apply_header_alignments(doc)
        self._apply_display_types(doc, ctx or {})
        self._replace_symbols(doc)
        out = io.BytesIO()
        doc.save(out)
        out.seek(0)
        return out

    def render(self, syllabus=None, syllabus_json: dict | None = None) -> io.BytesIO:
        """Thực thi pipeline render đề cương thành file DOCX dạng BytesIO."""
        if not syllabus and not syllabus_json:
            raise ValueError("Syllabus không được rỗng.")

        raw_json = self._resolve_raw_json(syllabus, syllabus_json)
        data_ctx = SyllabusDataMapper(raw_json).build()

        doc = Document(self._inject_named_styles())
        self._apply_header_alignments(doc)
        self._apply_display_types(doc, data_ctx)
        self._replace_symbols(doc)
        self._delegate_to_sub_renderers(doc, raw_json, data_ctx)

        render_dynamic_tables(doc, data_ctx)
        doc = self._render_scalars(doc, data_ctx)
        self._apply_table_overrides(doc)

        out_buf = io.BytesIO()
        doc.save(out_buf)
        out_buf.seek(0)
        return out_buf

    @staticmethod
    def _resolve_raw_json(syllabus, syllabus_json: dict | None = None) -> dict:
        """Chuẩn hóa đối tượng syllabus hoặc dict thành dữ liệu JSON thô."""
        if syllabus_json is not None:
            return syllabus_json
        if isinstance(syllabus, dict):
            return syllabus
        from syllabuses.serializer import SyllabusDetailSerializer
        return SyllabusDetailSerializer(syllabus).data

    def _inject_named_styles(self) -> io.BytesIO:
        """Bơm các named styles từ block_layout vào template DOCX."""
        named_styles = self.block_layout.get("named_styles")
        if not named_styles:
            return io.BytesIO(self.template_bytes)
        return StylesXmlInjector.inject(self.template_bytes, self.block_layout)

    @staticmethod
    def _format_runs(p, cfg: dict) -> None:
        """Áp dụng căn lề đoạn và định dạng font cho từng run trong đoạn."""
        if not cfg:
            return
        if cfg.get("alignment"):
            p.alignment = ALIGN_MAP.get(cfg["alignment"].upper(), p.alignment)
        italic, bold = cfg.get("italic"), cfg.get("bold")
        fn, fs = cfg.get("font_name"), cfg.get("font_size_pt")
        for r in p.runs:
            if italic is not None:
                r.font.italic = bool(italic)
            if bold is not None:
                r.font.bold = bool(bold)
            if fn:
                r.font.name = fn
            if fs:
                r.font.size = Pt(float(fs))

    @staticmethod
    def _resolve_paragraph_style_key(text_upper: str) -> str | None:
        """Xác định khóa named_style khớp với nội dung dòng văn bản V2."""
        for keywords, style_key in HEADER_KEYWORD_RULES:
            if any(kw in text_upper for kw in keywords):
                return style_key
        if text_upper.startswith(ROMAN_HEADING_PREFIXES):
            return "SYLLABUS_HEADING_1"
        return None
    
    def _apply_header_alignments(self, doc: Document) -> None:
        """Áp dụng style căn lề cho tiêu ngữ, tiêu đề chính và đề mục."""
        named_styles = self.block_layout.get("named_styles", {})
        if not named_styles:
            return
        body_italic = named_styles.get("SYLLABUS_BODY", {}).get("italic")

        for p in doc.paragraphs:
            text_upper = p.text.strip().upper()
            if not text_upper:
                continue
            style_key = self._resolve_paragraph_style_key(text_upper)
            if style_key:
                self._format_runs(p, named_styles.get(style_key, {}))
                continue
            if body_italic is None:
                continue
            for r in p.runs:
                r.font.italic = bool(body_italic)

    def _apply_display_types(self, doc: Document, ctx: dict) -> None:
        """Áp dụng kiểu hiển thị tùy biến cho các mục trong tài liệu."""
        display_types = self.block_layout.get("section_display_types", {})
        if display_types and str(display_types.get("CREDITS", "TABLE")).upper() == "TEXT":
            self._convert_credits_to_text(doc, ctx)

    @staticmethod
    def _convert_credits_to_text(doc: Document, ctx: dict) -> None:
        """Chuyển đổi bảng số tín chỉ thành đoạn văn bản tóm tắt."""
        for table in doc.tables:
            first_row = " ".join(c.text.strip() for c in table.rows[0].cells).lower() if table.rows else ""
            if "tổng số" not in first_row and "total" not in first_row:
                continue
            if len(table.rows) < 2:
                continue
            tot, th, pr, st = ctx.get("CREDIT_TOTAL", "3"), ctx.get("CREDIT_THEORY", "2"), ctx.get("CREDIT_PRACTICE", "1"), ctx.get("CREDIT_SELF_STUDY", "90")
            # add_paragraph() luôn chèn đoạn mới ở cuối file; dùng addprevious()
            # của lxml để dời nút XML lên đúng vị trí bảng rồi xóa bảng cũ.
            new_p = doc.add_paragraph(f"• Số tín chỉ: {tot} (Lý thuyết: {th}, Thực hành: {pr}, Tự học: {st} giờ)")
            table._element.addprevious(new_p._element)
            table._element.getparent().remove(table._element)
            break

    # [Kỹ thuật: Generator Flattening (yield / yield from)]
    # Gom việc duyệt cây Word (đoạn văn body + bảng -> hàng -> ô -> đoạn văn)
    # vào 1 generator phẳng để hàm nghiệp vụ chỉ cần 1 vòng for duy nhất.
    @staticmethod
    def _iter_all_paragraphs(doc: Document):
        """Duyệt phẳng toàn bộ đoạn văn trong body và trong mọi ô của bảng."""
        yield from doc.paragraphs
        for table in doc.tables:
            for row in table.rows:
                yield from (p for cell in row.cells for p in cell.paragraphs)

    def _replace_symbols(self, doc: Document) -> None:
        """Đổi ký hiệu checkbox sang radio trong đoạn văn và bảng nếu bật."""
        if str(self.block_layout.get("symbol_style", "CHECKBOX")).upper() != "RADIO":
            return

        for p in self._iter_all_paragraphs(doc):
            self._replace_runs_symbol(p)

    @staticmethod
    def _replace_runs_symbol(p) -> None:
        """Thay thế ký tự hộp kiểm ☐/☑ thành nút chọn ◯/◉ trong các run."""
        for run in p.runs:
            if "☐" in run.text or "☑" in run.text:
                run.text = run.text.replace("☐", "◯").replace("☑", "◉")

    @staticmethod
    def _iter_sub_sections(raw_json: dict):
        """Duyệt phẳng danh sách tiểu mục từ mọi phần lớn trong raw_json."""
        for main_sec in raw_json.get("main_sections") or []:
            yield from main_sec.get("sub_sections", [])

    @classmethod
    def _delegate_to_sub_renderers(cls, doc: Document, raw_json: dict, data_ctx: dict) -> None:
        """Ủy quyền render các mục con cho các SubRenderer tương ứng."""
        for sub in cls._iter_sub_sections(raw_json):
            for r in SubRendererFactory.get_renderers(sub):
                r.render(doc, sub, data_ctx)

    # [docxtpl] Các lệnh cơ bản để điền dữ liệu vào file Word mẫu:
    # - DocxTemplate(buf): nạp file .docx (từ đường dẫn hoặc io.BytesIO).
    # - jinja2.Environment(...): đổi cú pháp thẻ từ {{ var }} sang [[ var ]].
    # - tpl.render(ctx, jinja_env=env): thay thẻ bằng dữ liệu, giữ nguyên style.
    # - tpl.save(out): lưu file kết quả ra bộ nhớ (BytesIO) hoặc đĩa.
    # [docxtpl] Dùng helper chung render_docx_template() từ handlers/docx_utils.py.
    @staticmethod
    def _render_scalars(doc: Document, data_context: dict) -> Document:
        """Điền các biến scalar dạng [[...]] bằng DocxTemplate và Jinja2."""
        buf = io.BytesIO()
        doc.save(buf)
        buf.seek(0)
        tpl = DocxTemplate(buf)
        env = jinja2.Environment(variable_start_string="[[", variable_end_string="]]", autoescape=False)
        try:
            tpl.render(data_context, jinja_env=env)
        except Exception:
            pass
        out = io.BytesIO()
        tpl.save(out)
        out.seek(0)
        return Document(out)

    # [Kỹ thuật: Extract Method (SRP) làm phẳng 4 cấp for lồng nhau]
    # Tách thao tác tô nền (<w:shd>) và định dạng chữ của 1 ô thành 2 helper
    # riêng để _apply_table_overrides chỉ còn 2 cấp duyệt (bảng -> ô header).
    @staticmethod
    def _apply_cell_shading(cell, shd_xml: str, shd_tag: str) -> None:
        """Xóa thẻ màu nền cũ và gán thẻ shading OOXML mới cho một ô bảng."""
        tcPr = cell._tc.get_or_add_tcPr()
        for old in tcPr.findall(shd_tag):
            tcPr.remove(old)
        tcPr.append(parse_xml(shd_xml))

    @staticmethod
    def _apply_cell_font_style(cell, italic, bold) -> None:
        """Ghi đè kiểu in nghiêng/in đậm cho toàn bộ run trong một ô bảng."""
        for cp in cell.paragraphs:
            for cr in cp.runs:
                if italic is not None:
                    cr.font.italic = bool(italic)
                if bold is not None:
                    cr.font.bold = bool(bold)

    def _apply_table_overrides(self, doc: Document) -> None:
        """Áp dụng màu nền và kiểu chữ ghi đè cho hàng tiêu đề của bảng."""
        cfg = self.block_layout.get("table_structures", {}).get("SYLLABUS_TABLE_HEADER", {})
        fill_hex, th_i, th_b = cfg.get("cell_fill_hex"), cfg.get("italic"), cfg.get("bold")
        # Tạo thẻ shading OOXML <w:shd w:fill="RRGGBB"/> và Clark notation {URI}shd.
        # Tạo thẻ shading OOXML <w:shd w:fill="RRGGBB"/> và Clark notation qua wtag("shd").
        shd_xml = f'<w:shd {nsdecls("w")} w:fill="{fill_hex.replace("#", "").upper()}"/>' if fill_hex else None
        shd_tag = f'{{{nsdecls("w").split("=")[1].strip(chr(34))}}}shd'
        shd_tag = wtag("shd")

        for table in doc.tables:
            if not table.rows:
                continue
            for cell in table.rows[0].cells:
                if shd_xml:
                    self._apply_cell_shading(cell, shd_xml, shd_tag)
                if th_i is not None or th_b is not None:
                    self._apply_cell_font_style(cell, th_i, th_b)
