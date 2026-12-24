"""Các Base ViewSet dùng chung để chuẩn hóa kế thừa và giới hạn đúng tập endpoint cần thiết."""
from rest_framework import mixins, viewsets


class ListOnlyViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """ViewSet chỉ mở endpoint GET danh sách (list)."""


class ListCreateViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    """ViewSet chỉ mở endpoint GET danh sách (list) và POST tạo mới (create)."""


class CatalogCrudViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """ViewSet CRUD cho danh mục không mở endpoint GET chi tiết (retrieve)."""
