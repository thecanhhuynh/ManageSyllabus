from django.db.models import Count
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.response import Response

from services.cache.cache_service import CachedCatalogMixin
from syllabuses.core import perms


class ListOnlyViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    pass


class ListCreateViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    pass


class CatalogCrudViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    pass


class SimpleNamedCatalogViewSet(CachedCatalogMixin, CatalogCrudViewSet):
    pagination_class = None
    entity_label: str = "mục"
    usage_relation: str = ""
    usage_unit_label: str = "đề cương"
    max_name_length: int = 100
    allow_authenticated_create: bool = False
    cache_bypass_params: tuple[str, ...] = ("q", "search", "include_usage")

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [permissions.IsAuthenticated()]
        if self.action == "create" and self.allow_authenticated_create:
            return [permissions.IsAuthenticated()]
        return [(perms.IsAdmin | perms.IsSpecialist)()]

    def _validate_name(self, raw_name, exclude_id=None):
        name = " ".join(str(raw_name or "").split())
        if not name:
            return None, Response(
                {"err_msg": f"Tên {self.entity_label} không được để trống."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(name) > self.max_name_length:
            return None, Response(
                {"err_msg": f"Tên {self.entity_label} tối đa {self.max_name_length} ký tự."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        qs = self.get_queryset().filter(name__iexact=name)
        if exclude_id is not None:
            qs = qs.exclude(id=exclude_id)
        if qs.exists():
            return None, Response(
                {"err_msg": f'{self.entity_label.capitalize()} "{name}" đã tồn tại.'},
                status=status.HTTP_409_CONFLICT,
            )
        return name, None

    def _count_usage(self, instance) -> int:
        if not self.usage_relation:
            return 0
        row = (
            self.get_queryset()
            .filter(id=instance.id)
            .annotate(_usage_count=Count(self.usage_relation, distinct=True))
            .values("_usage_count")
            .first()
        )
        return int(row["_usage_count"]) if row else 0

    def list(self, request, *args, **kwargs):
        if not request.query_params.get("include_usage"):
            return super().list(request, *args, **kwargs)
        qs = self.get_queryset().order_by("id")
        if self.usage_relation:
            qs = qs.annotate(_usage_count=Count(self.usage_relation, distinct=True))
        data = [
            {
                "id": obj.id,
                "name": obj.name,
                "usage_count": int(getattr(obj, "_usage_count", 0)),
            }
            for obj in qs
        ]
        return Response(data)

    def create(self, request, *args, **kwargs):
        name, err = self._validate_name(request.data.get("name"))
        if err:
            return err
        model_cls = self.get_queryset().model
        obj = model_cls.objects.create(name=name)
        self.invalidate_catalog_cache()
        payload = dict(self.get_serializer(obj).data)
        payload["usage_count"] = 0
        return Response(payload, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        name, err = self._validate_name(request.data.get("name"), exclude_id=instance.id)
        if err:
            return err
        instance.name = name
        instance.save(update_fields=["name"])
        self.invalidate_catalog_cache()
        payload = dict(self.get_serializer(instance).data)
        payload["usage_count"] = self._count_usage(instance)
        return Response(payload, status=status.HTTP_200_OK)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        usage_count = self._count_usage(instance)
        if usage_count > 0:
            return Response(
                {
                    "err_msg": (
                        f'Không thể xóa "{instance.name}" vì đang được sử dụng trong '
                        f"{usage_count} {self.usage_unit_label}."
                    )
                },
                status=status.HTTP_409_CONFLICT,
            )
        instance.delete()
        self.invalidate_catalog_cache()
        return Response(status=status.HTTP_204_NO_CONTENT)
