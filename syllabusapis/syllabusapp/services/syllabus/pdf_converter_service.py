import httpx
from django.conf import settings

DEFAULT_GOTENBERG_URL = "http://127.0.0.1:3001"
DEFAULT_GOTENBERG_TIMEOUT = 30.0
LIBREOFFICE_CONVERT_PATH = "/forms/libreoffice/convert"
DOCX_MIME_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class PdfConversionError(Exception):
    pass


class PdfConverterService:

    @staticmethod
    def _build_convert_url() -> str:
        base_url = getattr(settings, "GOTENBERG_URL", DEFAULT_GOTENBERG_URL)
        return f"{str(base_url).rstrip('/')}{LIBREOFFICE_CONVERT_PATH}"

    @staticmethod
    def _get_timeout() -> float:
        return float(getattr(settings, "GOTENBERG_TIMEOUT", DEFAULT_GOTENBERG_TIMEOUT))

    @classmethod
    def convert_docx_to_pdf(cls, docx_bytes: bytes, filename: str = "syllabus.docx") -> bytes:
        if not docx_bytes:
            raise PdfConversionError("Dữ liệu tệp Word trống, không thể chuyển đổi sang PDF.")

        url = cls._build_convert_url()
        timeout = cls._get_timeout()
        files = {"files": (filename, docx_bytes, DOCX_MIME_TYPE)}

        try:
            response = httpx.post(url, files=files, timeout=timeout)
        except httpx.TimeoutException as err:
            raise PdfConversionError(
                "Quá thời gian chuyển đổi PDF. Vui lòng thử lại sau."
            ) from err
        except httpx.RequestError as err:
            raise PdfConversionError(
                "Dịch vụ chuyển đổi PDF tạm thời không khả dụng. Vui lòng thử lại sau hoặc xuất tệp Word."
            ) from err

        if response.status_code != 200 or not response.content.startswith(b"%PDF"):
            raise PdfConversionError(
                "Không thể chuyển đổi tệp Word sang PDF. Vui lòng thử lại sau."
            )
        return response.content
