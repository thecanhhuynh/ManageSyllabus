from rest_framework import serializers


def collapse_spaces(raw_value) -> str:
    return " ".join(str(raw_value or "").split())


def normalize_and_validate_unique(
    model_cls,
    field_name: str,
    raw_value,
    entity_label: str,
    instance=None,
    uppercase: bool = False,
) -> str:
    cleaned = collapse_spaces(raw_value)
    if uppercase:
        cleaned = cleaned.upper()
    if not cleaned:
        raise serializers.ValidationError(f"{entity_label} không được để trống.")
    qs = model_cls.objects.filter(**{f"{field_name}__iexact": cleaned})
    if instance and getattr(instance, "pk", None):
        qs = qs.exclude(pk=instance.pk)
    if qs.exists():
        raise serializers.ValidationError(f'{entity_label} "{cleaned}" đã tồn tại.')
    return cleaned
