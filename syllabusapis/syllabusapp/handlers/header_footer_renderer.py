"""Facade HeaderFooterRenderer điều phối HeaderSectionRenderer, FooterSignatureRenderer và PageNumberRenderer."""
from docx import Document

from handlers.header_footer.footer_signature_renderer import FooterSignatureRenderer
from handlers.header_footer.header_section_renderer import (
    DEFAULT_HEADER_LINES,
    DEFAULT_TITLE_LINES,
    HeaderSectionRenderer,
)
from handlers.header_footer.page_number_renderer import PageNumberRenderer
from handlers.header_footer.style_helpers import ALIGNMENT_MAP, apply_line_style, apply_run_color


class HeaderFooterRenderer:
    """Facade tạo khối Header, Footer chữ ký và đánh số trang trong file DOCX."""

    _apply_run_color = staticmethod(apply_run_color)
    _apply_line_style = staticmethod(apply_line_style)
    _resolve_logo_path = staticmethod(HeaderSectionRenderer.resolve_logo_path)
    _render_logo = staticmethod(HeaderSectionRenderer.render_logo)
    _append_word_field = staticmethod(PageNumberRenderer.append_word_field)
    _get_user_display_name = staticmethod(FooterSignatureRenderer.get_user_display_name)
    _format_date_text = staticmethod(FooterSignatureRenderer.format_date_text)
    _get_sig_img_path = staticmethod(FooterSignatureRenderer.get_sig_img_path)

    def __init__(self):
        self.header_renderer = HeaderSectionRenderer()
        self.footer_renderer = FooterSignatureRenderer()
        self.page_number_renderer = PageNumberRenderer()

    def render_header(self, doc: Document, config: dict | None = None) -> None:
        """Render toàn bộ phần đầu trang gồm logo, phụ lục, tiêu ngữ và tiêu đề."""
        self.header_renderer.render(doc, config)

    def render_footer(self, doc: Document, config: dict | None = None, syllabus=None) -> None:
        """Render dòng ngày ban hành và bảng chữ ký ở cuối nội dung tài liệu."""
        self.footer_renderer.render(doc, config, syllabus=syllabus)

    def render_page_number_footer(self, doc: Document) -> None:
        """Thêm đánh dấu số trang (Trang X / Y) vào footer cuối mỗi trang cho tất cả section."""
        self.page_number_renderer.render(doc)

    def _populate_page_number_footer(self, footer, page_num: int = 1, total_pages: int = 1) -> None:
        """Ủy quyền điền số trang cho PageNumberRenderer."""
        self.page_number_renderer.populate_footer(footer, page_num=page_num, total_pages=total_pages)

    def _get_signature_cell_info(self, index: int, col_data: dict, syllabus) -> dict:
        """Ủy quyền tra cứu thông tin chữ ký theo vai trò cho FooterSignatureRenderer."""
        return self.footer_renderer.get_signature_cell_info(index, col_data, syllabus)

    def _render_signature_table(self, doc: Document, config: dict, syllabus=None) -> None:
        """Ủy quyền vẽ bảng chữ ký cho FooterSignatureRenderer."""
        self.footer_renderer.render_signature_table(doc, config, syllabus=syllabus)
