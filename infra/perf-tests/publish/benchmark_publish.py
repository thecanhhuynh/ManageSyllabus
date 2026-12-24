"""Benchmark script cho Spring Boot POST /api/publish-template/{id} trên dữ liệu thật."""
import argparse
import copy
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[3]
DJANGO_DIR = ROOT_DIR / "syllabusapis" / "syllabusapp"
TOKENS_FILE = ROOT_DIR / "infra" / "perf-tests" / "sse" / "scripts" / "tokens.json"

sys.path.insert(0, str(DJANGO_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "syllabusapp.settings")

import django  # noqa: E402

django.setup()

from django.db import transaction  # noqa: E402
from syllabuses.management.commands.seed_sse_perf_tokens import Command as SeedCmd  # noqa: E402
from syllabuses.models import (  # noqa: E402
    Lecturer,
    Syllabus,
    TemplateBlock,
    TemplateMainSection,
    TemplateSelectionSubSection,
    TemplateSubSection,
    TemplateSyllabus,
    TemplateTableSubSection,
    TemplateTextSubSection,
    User,
)

PARENT_NAME_PREFIX = "Perf Publish Parent N="
CHILD_NAME_PREFIX = "Perf Publish Child Draft N="
SPRING_BASE_URL = "http://127.0.0.1:8080"


def _clone_template_structure(src: TemplateSyllabus, dst: TemplateSyllabus) -> None:
    """Clone đầy đủ TemplateMainSection, TemplateSubSection và các bảng con từ Template gốc."""
    TemplateBlock.objects.bulk_create([
        TemplateBlock(
            template=dst,
            code=b.code,
            name=b.name,
            block_type=b.block_type,
            xml_template=b.xml_template,
            style_config=copy.deepcopy(b.style_config),
            position=b.position,
            is_active=b.is_active,
        )
        for b in TemplateBlock.objects.filter(template=src)
    ])
    for main in TemplateMainSection.objects.filter(template=src).order_by("position"):
        new_main = TemplateMainSection.objects.create(
            template=dst,
            name=main.name,
            code=main.code,
            position=main.position,
        )
        for sub in TemplateSubSection.objects.filter(main_section=main).order_by("position"):
            common = {
                "main_section": new_main,
                "name": sub.name,
                "code": sub.code,
                "type": sub.type,
                "position": sub.position,
            }
            if hasattr(sub, "templatetextsubsection"):
                txt = sub.templatetextsubsection
                TemplateTextSubSection.objects.create(
                    **common,
                    display_mode=txt.display_mode,
                    place_holder=txt.place_holder,
                )
            elif hasattr(sub, "templateselectionsubsection"):
                sel = sub.templateselectionsubsection
                TemplateSelectionSubSection.objects.create(
                    **common,
                    attribute_group_id=sel.attribute_group_id,
                )
            elif hasattr(sub, "templatetablesubsection"):
                tbl = sub.templatetablesubsection
                TemplateTableSubSection.objects.create(
                    **common,
                    table_schema=copy.deepcopy(tbl.table_schema),
                )
            else:
                TemplateSubSection.objects.create(**common)


def _create_child_draft(src: TemplateSyllabus, parent: TemplateSyllabus, count: int) -> TemplateSyllabus:
    """Tạo draft child template trỏ parent_id về parent để test publish-template."""
    with transaction.atomic():
        child = TemplateSyllabus.objects.create(
            name=f"{CHILD_NAME_PREFIX}{count}",
            version=f"v{int(time.time()) % 10000}",
            is_active=False,
            parent=parent,
            block_layout=copy.deepcopy(src.block_layout),
        )
        _clone_template_structure(src, child)
    return child


def cmd_setup(count: int, source_template_id: int, source_syllabus_id: int) -> None:
    """Tạo parent template với N đề cương thật (clone từ Syllabus #1) và 1 child draft template."""
    cmd_cleanup()
    src_tpl = TemplateSyllabus.objects.get(pk=source_template_id)
    src_syl = Syllabus.objects.select_related("subject", "faculty").get(pk=source_syllabus_id)
    seed_cmd = SeedCmd()
    src_bundle = seed_cmd._load_source_syllabus_bundle(src_syl)

    owner_user = User.objects.filter(username__startswith="perf_sse_vu_").first() or User.objects.first()
    lecturer, _ = Lecturer.objects.get_or_create(
        user=owner_user, defaults={"faculty": src_syl.faculty, "room": "P.501"}
    )

    with transaction.atomic():
        parent = TemplateSyllabus.objects.create(
            name=f"{PARENT_NAME_PREFIX}{count}",
            version="v1-perf",
            is_active=True,
            block_layout=copy.deepcopy(src_tpl.block_layout),
        )
        _clone_template_structure(src_tpl, parent)

    t0 = time.perf_counter()
    batch_size = 20
    for start in range(0, count, batch_size):
        with transaction.atomic():
            for idx in range(start + 1, min(start + batch_size, count) + 1):
                seed_cmd._clone_single_syllabus(src_syl, src_bundle, parent, lecturer, idx)
    seed_sec = time.perf_counter() - t0

    child = _create_child_draft(src_tpl, parent, count)
    print(json.dumps({
        "parent_id": parent.id,
        "child_id": child.id,
        "count": count,
        "seed_seconds": round(seed_sec, 2),
    }, indent=2))


def cmd_reset(parent_id: int, source_template_id: int) -> None:
    """Xóa child template cũ và tạo lại child draft mới trỏ cùng parent_id."""
    parent = TemplateSyllabus.objects.get(pk=parent_id)
    src_tpl = TemplateSyllabus.objects.get(pk=source_template_id)
    Syllabus.objects.filter(template__parent=parent).delete()
    TemplateSyllabus.objects.filter(parent=parent).delete()
    parent.is_active = True
    parent.save(update_fields=["is_active"])
    count = Syllabus.objects.filter(template=parent).count()
    child = _create_child_draft(src_tpl, parent, count)
    print(json.dumps({
        "parent_id": parent.id,
        "child_id": child.id,
        "count": count,
    }, indent=2))


def _scrape_prometheus() -> dict:
    """Đọc JVM heap và custom publish metrics từ Spring Boot /actuator/prometheus."""
    url = f"{SPRING_BASE_URL}/actuator/prometheus"
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            text = resp.read().decode("utf-8", errors="ignore")
    except Exception as exc:
        return {"error": str(exc)}

    heap_used = 0.0
    for line in text.splitlines():
        if line.startswith('jvm_memory_used_bytes{') and 'area="heap"' in line:
            parts = line.rsplit(" ", 1)
            if len(parts) == 2:
                heap_used += float(parts[1])

    def _extract(metric_prefix: str):
        for line in text.splitlines():
            if line.startswith(metric_prefix):
                parts = line.rsplit(" ", 1)
                if len(parts) == 2:
                    return float(parts[1])
        return None

    return {
        "jvm_heap_used_mb": round(heap_used / (1024 * 1024), 2),
        "publish_timer_count": _extract("publish_template_clone_duration_seconds_count"),
        "publish_timer_sum_sec": _extract("publish_template_clone_duration_seconds_sum"),
        "publish_syllabuses_cloned_total": _extract("publish_template_syllabuses_cloned_total"),
    }


def _load_specialist_token() -> str:
    data = json.loads(TOKENS_FILE.read_text(encoding="utf-8"))
    return data["specialist_token"]


def cmd_run(child_id: int, label: str, timeout: int) -> None:
    """Gọi POST /api/publish-template/{child_id} và đo latency + JVM heap + DB count."""
    token = _load_specialist_token()
    metrics_before = _scrape_prometheus()
    url = f"{SPRING_BASE_URL}/api/publish-template/{child_id}"
    req = urllib.request.Request(
        url,
        data=b"",
        method="POST",
        headers={"Authorization": f"Bearer {token}"},
    )
    t0 = time.perf_counter()
    status = 0
    body = ""
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status
            body = resp.read().decode("utf-8", errors="ignore")
    except urllib.error.HTTPError as exc:
        status = exc.code
        body = exc.read().decode("utf-8", errors="ignore")
    duration = time.perf_counter() - t0
    metrics_after = _scrape_prometheus()
    cloned_count = Syllabus.objects.filter(template_id=child_id).count()
    rate = round(cloned_count / duration, 2) if duration > 0 else 0.0

    print(json.dumps({
        "label": label,
        "child_id": child_id,
        "http_status": status,
        "response_body": body,
        "duration_seconds": round(duration, 3),
        "cloned_syllabuses": cloned_count,
        "throughput_syllabuses_per_sec": rate,
        "metrics_before": metrics_before,
        "metrics_after": metrics_after,
    }, indent=2, ensure_ascii=False))


def cmd_cleanup() -> None:
    """Xóa toàn bộ template và syllabus benchmark publish (không đụng Template #1 / Syllabus #1)."""
    del_child_syl, _ = Syllabus.objects.filter(template__name__startswith=CHILD_NAME_PREFIX).delete()
    del_child_tpl, _ = TemplateSyllabus.objects.filter(name__startswith=CHILD_NAME_PREFIX).delete()
    del_parent_syl, _ = Syllabus.objects.filter(template__name__startswith=PARENT_NAME_PREFIX).delete()
    del_parent_tpl, _ = TemplateSyllabus.objects.filter(name__startswith=PARENT_NAME_PREFIX).delete()
    print(json.dumps({
        "deleted_child_syllabuses": del_child_syl,
        "deleted_child_templates": del_child_tpl,
        "deleted_parent_syllabuses": del_parent_syl,
        "deleted_parent_templates": del_parent_tpl,
    }, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_setup = sub.add_parser("setup")
    p_setup.add_argument("--count", type=int, default=100)
    p_setup.add_argument("--source-template-id", type=int, default=1)
    p_setup.add_argument("--source-syllabus-id", type=int, default=1)

    p_reset = sub.add_parser("reset")
    p_reset.add_argument("--parent-id", type=int, required=True)
    p_reset.add_argument("--source-template-id", type=int, default=1)

    p_run = sub.add_parser("run")
    p_run.add_argument("--child-id", type=int, required=True)
    p_run.add_argument("--label", type=str, default="BEFORE")
    p_run.add_argument("--timeout", type=int, default=600)

    sub.add_parser("cleanup")

    args = parser.parse_args()
    if args.cmd == "setup":
        cmd_setup(args.count, args.source_template_id, args.source_syllabus_id)
    elif args.cmd == "reset":
        cmd_reset(args.parent_id, args.source_template_id)
    elif args.cmd == "run":
        cmd_run(args.child_id, args.label, args.timeout)
    elif args.cmd == "cleanup":
        cmd_cleanup()


if __name__ == "__main__":
    main()
