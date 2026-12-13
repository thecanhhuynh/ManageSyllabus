"""DRF Exception Handler chuẩn hóa mọi phản hồi lỗi về cấu trúc `{"err_msg": "..."}`."""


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
            field_errors.append(f"{field}: {text}")
    return "; ".join(field_errors)


def custom_exception_handler(exc, context):
    """Chuẩn hóa mọi exception DRF (400/401/403/404/409/429) về khóa `err_msg`."""
    from rest_framework.views import exception_handler

    response = exception_handler(exc, context)
    if response is None:
        return None

    err_msg = extract_error_message(response.data) or "Đã xảy ra lỗi không xác định."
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
