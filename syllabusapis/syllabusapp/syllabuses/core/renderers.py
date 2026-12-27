from rest_framework.renderers import JSONRenderer

from syllabuses.core.exception_handler import extract_error_message


class StandardMessageRenderer(JSONRenderer):

    def render(self, data, accepted_media_type=None, renderer_context=None):
        if data is None or not isinstance(data, dict) or not renderer_context:
            return super().render(data, accepted_media_type, renderer_context)

        response = renderer_context.get("response")
        status_code = getattr(response, "status_code", 200)
        normalized = self._normalize_payload(data, status_code)
        return super().render(normalized, accepted_media_type, renderer_context)

    @staticmethod
    def _normalize_payload(data: dict, status_code: int) -> dict:
        payload = dict(data)
        if status_code >= 400:
            if "err_msg" not in payload:
                err_msg = extract_error_message(payload)
                if err_msg:
                    payload["err_msg"] = err_msg
            payload.pop("error", None)
            payload.pop("detail", None)
            return payload

        if status_code in (200, 201) and "message" in payload and "msg" not in payload:
            payload["msg"] = payload.pop("message")
        return payload
