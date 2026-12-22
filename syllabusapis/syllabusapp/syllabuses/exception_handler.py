"""DRF Exception Handler chuẩn hóa mọi phản hồi lỗi về cấu trúc `{"err_msg": "..."}`."""
import math

FIELD_LABELS = {
    "username": "Tên đăng nhập",
    "password": "Mật khẩu",
    "email": "Email",
    "first_name": "Tên",
    "last_name": "Họ",
    "name": "Tên",
    "code": "Mã",
    "version": "Phiên bản",
    "file": "Tệp tải lên",
    "faculty": "Khoa",
    "major": "Chuyên ngành",
    "subject": "Môn học",
    "credit": "Tín chỉ",
    "academic_year": "Năm học",
    "user_role": "Vai trò",
    "table_code": "Mã bảng",
    "column_label": "Tên cột",
    "block_layout": "Cấu hình định dạng",
    "style_config": "Cấu hình kiểu dáng",
    "start_date_edition": "Ngày bắt đầu biên soạn",
    "end_date_edition": "Ngày kết thúc biên soạn",
}

ENGLISH_DETAIL_MAP = {
    "Authentication credentials were not provided.": "Vui lòng đăng nhập để thực hiện thao tác này.",
    "Invalid token.": "Phiên đăng nhập không hợp lệ hoặc đã hết hạn.",
    "You do not have permission to perform this action.": "Bạn không có quyền thực hiện thao tác này.",
    "Not found.": "Không tìm thấy dữ liệu yêu cầu.",
    "No matches the given query.": "Không tìm thấy dữ liệu phù hợp.",
    "JSON parse error": "Dữ liệu gửi lên không đúng định dạng.",
}


def _flatten_error_value(value) -> str:
    """Rút gọn giá trị lỗi lồng nhau (list/dict/ErrorDetail) thành chuỗi gọn."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        parts = [_flatten_error_value(item) for item in value]
        return "; ".join(part for part in parts if part)
    if isinstance(value, dict):
        return extract_error_message(value)
    return str(value).strip()


def _translate_standard_exception(exc, raw_msg: str) -> str:
    """Chuyển đổi các exception mặc định của DRF sang thông báo tiếng Việt thống nhất."""
    from django.http import Http404
    from rest_framework import exceptions

    if isinstance(exc, exceptions.Throttled):
        wait = getattr(exc, "wait", None)
        if wait:
            return f"Quá nhiều yêu cầu. Vui lòng thử lại sau {math.ceil(wait)} giây."
        return "Quá nhiều yêu cầu. Vui lòng thử lại sau giây lát."
    if isinstance(exc, exceptions.NotAuthenticated):
        return "Vui lòng đăng nhập để thực hiện thao tác này."
    if isinstance(exc, exceptions.PermissionDenied):
        return "Bạn không có quyền thực hiện thao tác này."
    if isinstance(exc, (exceptions.NotFound, Http404)):
        return "Không tìm thấy dữ liệu yêu cầu."
    if isinstance(exc, exceptions.MethodNotAllowed):
        return "Phương thức truy cập không được hỗ trợ."
    if isinstance(exc, exceptions.ParseError):
        return "Dữ liệu gửi lên không đúng định dạng."
    return ENGLISH_DETAIL_MAP.get(raw_msg, raw_msg)


def extract_error_message(data) -> str:
    """Trích xuất chuỗi thông báo lỗi rõ nghĩa nhất từ payload lỗi DRF."""
    if isinstance(data, str):
        return data.strip()
    if isinstance(data, list):
        return _flatten_error_value(data)
    if not isinstance(data, dict):
        return str(data).strip() if data is not None else ""

    for direct_key in ("err_msg", "error", "detail", "non_field_errors", "message"):
        if direct_key in data:
            msg = _flatten_error_value(data[direct_key])
            if msg:
                return msg

    field_errors = []
    for field, val in data.items():
        text = _flatten_error_value(val)
        if text:
            label = FIELD_LABELS.get(field, field)
            field_errors.append(f"{label}: {text}")
    return "; ".join(field_errors)


def custom_exception_handler(exc, context):
    """Chuẩn hóa mọi exception DRF (400/401/403/404/409/429) về khóa `err_msg` tiếng Việt."""
    from rest_framework.views import exception_handler

    response = exception_handler(exc, context)
    if response is None:
        return None

    raw_msg = extract_error_message(response.data) or "Đã xảy ra lỗi không xác định."
    err_msg = _translate_standard_exception(exc, raw_msg)
    if isinstance(response.data, dict):
        cleaned = {
            k: v
            for k, v in response.data.items()
            if k not in ("error", "detail", "err_msg", "message")
        }
        cleaned["err_msg"] = err_msg
        response.data = cleaned
        return response

    response.data = {"err_msg": err_msg}
    return response
