"""Package modular cho Header, Footer, Bảng chữ ký và Số trang DOCX."""
from .footer_signature_renderer import FooterSignatureRenderer
from .header_section_renderer import HeaderSectionRenderer
from .page_number_renderer import PageNumberRenderer
from .style_helpers import ALIGNMENT_MAP, apply_line_style, apply_run_color

__all__ = [
    "ALIGNMENT_MAP",
    "apply_line_style",
    "apply_run_color",
    "HeaderSectionRenderer",
    "FooterSignatureRenderer",
    "PageNumberRenderer",
]
