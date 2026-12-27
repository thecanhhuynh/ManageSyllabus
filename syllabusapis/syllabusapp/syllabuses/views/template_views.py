import logging

from django.db import transaction
from django.db.models import Count, OuterRef, Subquery, Value
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from handlers.block_style_validator import (
    get_default_block_layout as _default_block_layout,
    validate_block_layout as _validate_block_layout,
)
from handlers.shell_renderer import ShellDocxRenderer
from rest_framework import (
    parsers,
    permissions,
    status,
    viewsets,
)
from rest_framework.decorators import action
from rest_framework.response import Response
from services.cache.distributed_lock import RedisDistributedLock
from services.cache.docx_cache_service import DEFAULT_PREVIEW_TTL, DocxCacheService
from services.realtime.notify_service import NotifyService
from services.template import (
    TemplateBulkSpacingService,
    TemplateCloneService,
    TemplateHeaderFooterService,
)
from syllabuses.core import perms
from syllabuses.core.filters import TemplateFilter
from syllabuses.models import (
    CustomColumn,
    Syllabus,
    TemplateBlock,
    TemplateMainSection,
    TemplateSyllabus,
    generate_custom_column_key,
)
from syllabuses.core.paginators import TemplatePagination
from syllabuses.serializer import (
    CustomColumnSerializer,
    TemplateBlockSerializer,
    TemplateSyllabusBasicSerializer,
    TemplateSyllabusSerializer,
)
from syllabuses.core.throttles import (
    BulkBroadcastIntervalThrottle,
    DocxExportIntervalThrottle,
    PreviewInlineGreedyThrottle,
    ReadGreedyThrottle,
    WriteGreedyThrottle,
)
logger = logging.getLogger(__name__)
PROTECTED_BASE_TEMPLATE_ID = 1


class TemplateSyllabusView(viewsets.ModelViewSet):
    throttle_classes = [ReadGreedyThrottle, WriteGreedyThrottle]
    queryset = TemplateSyllabus.objects.prefetch_related('main_sections__sub_sections').all()
    permission_classes = [perms.IsSpecialist | perms.IsAdmin]
    pagination_class = TemplatePagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = TemplateFilter

    def get_queryset(self):
        parent_count_sq = (
            Syllabus.objects.filter(template_id=OuterRef('parent_id'))
            .values('template_id')
            .annotate(total=Count('id'))
            .values('total')[:1]
        )
        qs = TemplateSyllabus.objects.annotate(
            annotated_syllabuses_count=Count('syllabuses', distinct=True),
            annotated_publish_syllabuses_count=Coalesce(Subquery(parent_count_sq), Value(0)),
        ).order_by('id')
        if self.action in ['retrieve', 'update', 'partial_update']:
            return qs.prefetch_related(
                'main_sections__sub_sections__templatetextsubsection',
                'main_sections__sub_sections__templateselectionsubsection',
                'main_sections__sub_sections__templatetablesubsection',
            )
        return qs

    def destroy(self, request, *args, **kwargs):
        template = self.get_object()
        if template.id == PROTECTED_BASE_TEMPLATE_ID:
            return Response(
                {"err_msg": "Không thể xóa đề cương mẫu gốc (ID = 1) dùng để kế thừa."},
                status=status.HTTP_403_FORBIDDEN,
            )
        template_name = template.name
        affected = NotifyService.collect_template_syllabus_recipients(template)
        self.perform_destroy(template)
        NotifyService.notify_template_deleted(template_name, affected)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(
        detail=True,
        methods=['post'],
        url_path='notify-published',
        throttle_classes=[BulkBroadcastIntervalThrottle],
    )
    def notify_published(self, request, pk=None):
        template = self.get_object()
        created = NotifyService.notify_template_published_syllabuses(template)
        return Response(
            {'notified_count': len(created)},
            status=status.HTTP_200_OK,
        )

    def get_serializer_class(self):
        if self.action in ['retrieve', 'update', 'partial_update']:
            return TemplateSyllabusSerializer
        return TemplateSyllabusBasicSerializer

    def get_permissions(self):
        if self.action == 'custom_columns' and self.request.method == 'GET':
            return [permissions.IsAuthenticated()]
        return [(perms.IsSpecialist | perms.IsAdmin)()]

    @action(detail=True, methods=['post'], url_path='clone', throttle_classes=[DocxExportIntervalThrottle])
    def clone_template(self, request, pk=None):
        with RedisDistributedLock(f"lock:template_clone:{pk}", timeout=30) as lock:
            if not lock.acquired:
                return Response(
                    {"err_msg": "Biểu mẫu đang được nhân bản, vui lòng đợi."},
                    status=status.HTTP_409_CONFLICT,
                )
            old_template = self.get_object()
            new_name = request.data.get("new_name", old_template.name)
            new_version = request.data.get("new_version", f"{old_template.version}_copy")
            try:
                new_template = TemplateCloneService.clone(old_template, new_name, new_version)
            except ValueError as err:
                return Response({"err_msg": str(err)}, status=status.HTTP_400_BAD_REQUEST)
            return Response(self.get_serializer(new_template).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get', 'patch'], url_path='style-config')
    def style_config(self, request, pk=None):
        template = self.get_object()

        if request.method == 'GET':
            return self._get_style_config(template)
        return self._patch_style_config(request, template)

    @staticmethod
    def _get_style_config(template):
        layout = template.block_layout or _default_block_layout()
        return Response({
            'template_name': template.name,
            'block_layout': layout,
            'layout_published_at': template.layout_published_at,
        }, status=status.HTTP_200_OK)

    @staticmethod
    def _patch_style_config(request, template):
        block_layout = request.data.get('block_layout')
        if not isinstance(block_layout, dict):
            return Response(
                {'err_msg': 'Dữ liệu cấu hình định dạng đề cương mẫu không hợp lệ.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        template.block_layout = block_layout
        template.save(update_fields=['block_layout'])
        from services.cache.syllabus_cache_service import SyllabusCacheService
        SyllabusCacheService.invalidate_template(template.id)

        should_notify = bool(request.data.get('notify'))
        should_sync = bool(request.data.get('sync_syllabuses'))
        if should_notify and template.is_active:
            NotifyService.notify_template_updated(
                template.id,
                template.name,
                label_overrides=(template.block_layout or {}).get('label_overrides', {}),
            )
            NotifyService.notify_template_lecturers(template, action_label='vừa được cập nhật')
        if should_sync and template.is_active:
            template.save()

        return Response({'msg': 'Đã lưu bản nháp thành công.'}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='publish-style', throttle_classes=[BulkBroadcastIntervalThrottle])
    def publish_style(self, request, pk=None):
        with RedisDistributedLock(f"lock:template_publish:{pk}", timeout=45) as lock:
            if not lock.acquired:
                return Response(
                    {"err_msg": "Biểu mẫu đang được ban hành, vui lòng đợi."},
                    status=status.HTTP_409_CONFLICT,
                )
            template = self.get_object()
            block_layout = request.data.get('block_layout')

            error = _validate_block_layout(block_layout)
            if error:
                return Response({'err_msg': error}, status=status.HTTP_400_BAD_REQUEST)

            template.block_layout = block_layout
            template.layout_published_at = timezone.now()
            template.is_active = True
            template.save(update_fields=['block_layout', 'layout_published_at', 'is_active'])
            from services.cache.syllabus_cache_service import SyllabusCacheService
            SyllabusCacheService.invalidate_template(template.id)

            NotifyService.notify_template_updated(
                template.id, template.name,
                label_overrides=(template.block_layout or {}).get('label_overrides', {})
            )
            NotifyService.notify_template_lecturers(template, action_label='vừa được ban hành')

            return Response({
                'msg': 'Ban hành đề cương mẫu thành công. Đã gửi thông báo đến các giảng viên.',
                'layout_published_at': template.layout_published_at,
            }, status=status.HTTP_200_OK)

    @action(detail=True, methods=['get', 'post'], url_path='blocks')
    def blocks(self, request, pk=None):
        template = self.get_object()
        if request.method == 'GET':
            from services.template.template_block_sync_service import TemplateBlockSyncService
            items = TemplateBlockSyncService.sync_blocks_for_template(template)
            return Response(TemplateBlockSerializer(items, many=True).data)

        incoming = request.data
        if 'blocks' in incoming and isinstance(incoming['blocks'], list):
            for item in incoming['blocks']:
                b_id = item.get('id')
                pos = item.get('position')
                if b_id and pos is not None:
                    TemplateBlock.objects.filter(id=b_id, template=template).update(position=pos)
            return Response({'msg': 'Cập nhật thứ tự thành công.'})

        data = dict(incoming)
        data['template'] = template.id
        serializer = TemplateBlockSerializer(data=data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save(template=template)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get', 'post'], url_path='custom-columns')
    def custom_columns(self, request, pk=None):
        template = self.get_object()
        if request.method == 'GET':
            qs = CustomColumn.objects.filter(template=template, is_active=True)
            table_code = request.query_params.get('table_code')
            if table_code:
                qs = qs.filter(table_code=table_code)
            return Response(CustomColumnSerializer(qs, many=True).data)

        table_code = request.data.get('table_code')
        if not table_code:
            return Response({'err_msg': 'Thiếu mã bảng cần thêm cột tùy biến.'}, status=status.HTTP_400_BAD_REQUEST)

        current_count = CustomColumn.objects.filter(template=template, table_code=table_code, is_active=True).count()
        if current_count >= 10:
            return Response({'err_msg': 'Mỗi bảng chỉ được tối đa 10 cột tùy biến.'}, status=status.HTTP_400_BAD_REQUEST)

        key = generate_custom_column_key(template.id, table_code)
        data = dict(request.data)
        data['template'] = template.id
        serializer = CustomColumnSerializer(data=data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        serializer.save(template=template, column_key=key)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get', 'patch'], url_path='header-footer')
    def header_footer(self, request, pk=None):
        template = self.get_object()
        if request.method == 'GET':
            return Response(TemplateHeaderFooterService.get_config(template))

        hf_data = request.data.get('header_footer', request.data)
        saved_hf, err_msg = TemplateHeaderFooterService.update_config(template, hf_data)
        if err_msg:
            return Response({'err_msg': err_msg}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'msg': 'Cập nhật đầu trang và chân trang thành công.', 'header_footer': saved_hf})

    @action(
        detail=True,
        methods=['post'],
        url_path='upload-logo',
        parser_classes=[parsers.MultiPartParser, parsers.FormParser],
    )
    def upload_logo(self, request, pk=None):
        template = self.get_object()
        logo_url, err_msg = TemplateHeaderFooterService.upload_logo(template, request.FILES.get('logo'))
        if err_msg:
            return Response({'err_msg': err_msg}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'logo_url': logo_url}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['delete'], url_path='delete-logo')
    def delete_logo(self, request, pk=None):
        template = self.get_object()
        ok, err_msg = TemplateHeaderFooterService.delete_logo(template)
        if not ok:
            return Response({'err_msg': err_msg}, status=status.HTTP_404_NOT_FOUND)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['post'], url_path='bulk-spacing', throttle_classes=[BulkBroadcastIntervalThrottle])
    def bulk_spacing(self, request, pk=None):
        template = self.get_object()
        payload, err = TemplateBulkSpacingService.execute_bulk(template, request.data)
        if err:
            return Response({"err_msg": err}, status=status.HTTP_400_BAD_REQUEST)
        return Response(payload)

    @staticmethod
    def _resolve_preview_syllabus(template, syllabus_id):
        if syllabus_id:
            return Syllabus.objects.filter(id=syllabus_id).first()
        return None

    @staticmethod
    def _build_preview_docx_response(
        docx_bytes: bytes, template_id: int, cache_status: str
    ) -> HttpResponse:
        resp = HttpResponse(
            docx_bytes,
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        resp["Content-Disposition"] = f'inline; filename="preview_template_{template_id}.docx"'
        resp["X-Docx-Cache"] = cache_status
        return resp

    @action(detail=True, methods=['post'], url_path='preview', throttle_classes=[DocxExportIntervalThrottle])
    def preview_template(self, request, pk=None):
        template = self.get_object()
        syllabus = self._resolve_preview_syllabus(template, request.data.get('syllabus_id'))

        block_layout = dict(request.data.get('block_layout') or template.block_layout or {})
        if 'header_footer' in request.data:
            block_layout['header_footer'] = request.data['header_footer']

        preview_key = DocxCacheService.build_preview_key(template, syllabus, block_layout)
        cached_bytes = DocxCacheService.get_docx_bytes(preview_key)
        if cached_bytes is not None:
            return self._build_preview_docx_response(cached_bytes, template.id, "HIT")

        try:
            renderer = ShellDocxRenderer()
            rendered_io = renderer.render(
                template=template,
                syllabus=syllabus,
                block_layout_override=block_layout,
            )
            docx_bytes = rendered_io.getvalue()
            DocxCacheService.set_docx_bytes(preview_key, docx_bytes, ttl=DEFAULT_PREVIEW_TTL)
            return self._build_preview_docx_response(docx_bytes, template.id, "MISS")
        except Exception as e:
            return Response(
                {"err_msg": f"Lỗi khi tạo bản xem trước: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=True, methods=['patch'], url_path=r'main-sections/(?P<ms_id>[^/.]+)/style')
    def update_main_section_style(self, request, pk=None, ms_id=None):
        template = self.get_object()
        ms = None
        if str(ms_id).isdigit():
            ms = TemplateMainSection.objects.filter(id=int(ms_id), template=template).first()
        if not ms:
            ms = TemplateMainSection.objects.filter(code=str(ms_id), template=template).first()
        if not ms:
            return Response({"err_msg": "Không tìm thấy phần lớn của đề cương mẫu."}, status=status.HTTP_404_NOT_FOUND)

        style_config = request.data.get("style_config")
        if style_config is not None and not isinstance(style_config, dict):
            return Response({"err_msg": "Dữ liệu cấu hình định dạng không hợp lệ."}, status=status.HTTP_400_BAD_REQUEST)

        layout = dict(template.block_layout or {})
        main_styles = dict(layout.get("main_sections_style", {}))
        main_styles[str(ms.id)] = style_config or {}
        if ms.code:
            main_styles[str(ms.code)] = style_config or {}
        layout["main_sections_style"] = main_styles
        template.block_layout = layout
        template.save(update_fields=["block_layout"])

        return Response({"status": "ok", "style_config": main_styles[str(ms.id)]}, status=status.HTTP_200_OK)


class TemplateBlockView(viewsets.ModelViewSet):
    queryset = TemplateBlock.objects.all()
    serializer_class = TemplateBlockSerializer
    permission_classes = [perms.IsSpecialist | perms.IsAdmin]

    def get_queryset(self):
        qs = TemplateBlock.objects.filter(is_active=True).select_related(
            'sub_section__templatetablesubsection'
        )
        template_id = self.request.query_params.get('template_id') or self.request.query_params.get('template')
        if template_id:
            try:
                from services.template.template_block_sync_service import TemplateBlockSyncService
                from syllabuses.models import TemplateSyllabus
                template = TemplateSyllabus.objects.filter(id=template_id).first()
                if template:
                    TemplateBlockSyncService.sync_blocks_for_template(template)
            except Exception:
                pass
            qs = qs.filter(template_id=template_id)
        return qs.order_by('position')

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=['is_active'])

    @staticmethod
    def _fallback_custom_columns_from_db(block):
        cfg = block.config or {}
        table_code = cfg.get("table_code") or cfg.get("code")
        if not table_code:
            return []
        return list(
            CustomColumn.objects.filter(
                template_id=block.template_id,
                table_code=table_code,
                is_active=True,
            ).order_by("position", "id").values(
                "column_key", "column_label", "column_type", "default_value", "level"
            )
        )

    @action(detail=True, methods=['post'], url_path='preview-inline', throttle_classes=[PreviewInlineGreedyThrottle])
    def preview_inline(self, request, pk=None, template_id=None):
        block = self.get_object()
        if template_id and str(block.template_id) != str(template_id):
            return Response({"err_msg": "Mục này không thuộc đề cương mẫu được chỉ định."}, status=status.HTTP_404_NOT_FOUND)

        style_config = request.data.get("style_config")
        if style_config is not None and not isinstance(style_config, dict):
            return Response({"err_msg": "Dữ liệu cấu hình định dạng không hợp lệ."}, status=status.HTTP_400_BAD_REQUEST)

        custom_columns = request.data.get("custom_columns")
        if custom_columns is None:
            custom_columns = self._fallback_custom_columns_from_db(block)

        object_ids = request.data.get("object_ids")
        with_context = bool(request.data.get("with_context", False))
        block_config = request.data.get("config")
        syllabus_id = request.data.get("syllabus_id")

        cache_key = DocxCacheService.build_inline_preview_key(
            block,
            style_config=style_config,
            custom_columns=custom_columns,
            object_ids=object_ids,
            with_context=with_context,
            block_config=block_config,
            syllabus_id=syllabus_id,
        )
        cached_data = DocxCacheService.get_json(cache_key)
        if cached_data is not None:
            resp = Response(cached_data, status=status.HTTP_200_OK)
            resp["X-Preview-Cache"] = "HIT"
            return resp

        try:
            from handlers.preview_builder import PreviewBuilder
            syllabus = Syllabus.objects.filter(id=syllabus_id).first() if syllabus_id else None
            data = PreviewBuilder.build(
                block,
                style_config=style_config,
                syllabus=syllabus,
                custom_columns=custom_columns,
                object_ids=object_ids,
                with_context=with_context,
                block_config=block_config,
            )
            DocxCacheService.set_json(cache_key, data)
            resp = Response(data, status=status.HTTP_200_OK)
            resp["X-Preview-Cache"] = "MISS"
            return resp
        except Exception:
            logger.exception("Preview inline failed for block %s", block.id)
            return Response({"err_msg": "Không thể tạo bản xem trước."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @staticmethod
    def _create_batch_custom_columns(template_id, table_code, existing_count, new_cols):
        created = []
        for idx, col_data in enumerate(new_cols):
            col_key = generate_custom_column_key(template_id, table_code)
            col = CustomColumn.objects.create(
                template_id=template_id,
                table_code=table_code,
                column_key=col_key,
                column_label=col_data.get("column_label", ""),
                column_type=col_data.get("column_type", "text"),
                default_value=col_data.get("default_value", ""),
                level=col_data.get("level", "root"),
                position=existing_count + idx + 1,
                is_active=True,
            )
            created.append({
                "id": col.id,
                "column_key": col.column_key,
                "column_label": col.column_label,
                "column_type": col.column_type,
                "default_value": col.default_value,
                "level": col.level,
                "table_code": col.table_code,
            })
        return created

    @staticmethod
    def _update_batch_custom_columns(template_id, updated_cols):
        updated_result = []
        for col_data in updated_cols:
            col_id = col_data.get("id")
            if not col_id:
                continue
            updated_rows = CustomColumn.objects.filter(
                id=col_id,
                template_id=template_id,
            ).update(
                column_label=col_data.get("column_label"),
                column_type=col_data.get("column_type"),
                default_value=col_data.get("default_value"),
                level=col_data.get("level", "root"),
            )
            if updated_rows <= 0:
                continue
            col = CustomColumn.objects.get(id=col_id)
            updated_result.append({
                "id": col.id,
                "column_key": col.column_key,
                "column_label": col.column_label,
                "column_type": col.column_type,
                "default_value": col.default_value,
                "level": col.level,
                "table_code": col.table_code,
            })
        return updated_result

    @staticmethod
    def _save_block_label_overrides(block, table_code: str, label_overrides: dict) -> None:
        if not label_overrides or not isinstance(label_overrides, dict):
            return
        tpl = block.template
        layout = dict(tpl.block_layout or {})
        all_overrides = dict(layout.get("label_overrides") or {})
        clean = dict(label_overrides)
        while any(isinstance(k, str) and k.lower() == table_code.lower() for k in clean.keys()):
            for k in list(clean.keys()):
                if isinstance(k, str) and k.lower() == table_code.lower() and isinstance(clean[k], dict):
                    clean = dict(clean[k])
                    break
        all_overrides[table_code] = clean
        layout["label_overrides"] = all_overrides
        tpl.block_layout = layout
        tpl.save(update_fields=["block_layout"])
        TemplateBlockView._sync_custom_table_schema(block, table_code, clean)

    @staticmethod
    def _sync_custom_table_schema(block, table_code: str, clean_overrides: dict) -> None:
        from syllabuses.models import TemplateTableSubSection
        tpl_sub = TemplateTableSubSection.objects.filter(
            main_section__template_id=block.template_id,
            code=table_code,
        ).first()
        if not tpl_sub or not tpl_sub.table_schema:
            return
        sch = dict(tpl_sub.table_schema)
        if "rowTitle" in clean_overrides:
            sch["firstColumnHeader"] = clean_overrides["rowTitle"]
        for c in sch.get("columns", []):
            cid = c.get("field") or c.get("id")
            if cid and cid in clean_overrides:
                c["headerName"] = clean_overrides[cid]
        tpl_sub.table_schema = sch
        tpl_sub.save(update_fields=["table_schema"])
        b_cfg = dict(block.config or {})
        b_cfg["table_schema"] = sch
        block.config = b_cfg
        block.save(update_fields=["config"])

    @classmethod
    def _sync_schedule_activity_types(cls, config: dict, table_code: str) -> dict:
        if table_code not in {"teaching_schedule", "teaching_sessions"}:
            return config
        if not isinstance(config, dict) or "activity_types" not in config:
            return config

        raw_list = config.get("activity_types")
        if not isinstance(raw_list, list) or len(raw_list) == 0:
            raise ValueError("Kế hoạch giảng dạy cần tối thiểu 1 hoạt động dạy và học.")

        resolved = []
        seen_names = set()
        for idx, item in enumerate(raw_list):
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            norm = name.lower()
            if not name or norm in seen_names:
                continue
            seen_names.add(norm)
            resolved.append({"id": idx + 1, "name": name})

        if not resolved:
            raise ValueError("Kế hoạch giảng dạy cần tối thiểu 1 hoạt động dạy và học hợp lệ.")

        next_cfg = dict(config)
        next_cfg["activity_types"] = resolved
        return next_cfg

    @staticmethod
    def _clear_stale_draft_overrides(block, cfg: dict) -> None:
        tpl = block.template
        layout = dict(tpl.block_layout or {})
        changed = False
        candidate_keys = {
            k for k in (block.code, (block.config or {}).get("code"), cfg.get("code")) if k
        }
        for section_key in ("block_styles", "block_configs"):
            section_map = layout.get(section_key)
            if not isinstance(section_map, dict):
                continue
            next_map = dict(section_map)
            if [k for k in candidate_keys if next_map.pop(k, None) is not None]:
                layout[section_key] = next_map
                changed = True
        if changed:
            tpl.block_layout = layout
            tpl.save(update_fields=["block_layout"])

    @action(detail=True, methods=['post'], url_path='batch-save', throttle_classes=[WriteGreedyThrottle])
    def batch_save(self, request, pk=None, template_id=None):
        block = self.get_object()
        if template_id and str(block.template_id) != str(template_id):
            return Response({"err_msg": "Mục này không thuộc đề cương mẫu hiện tại."}, status=status.HTTP_404_NOT_FOUND)

        style_config = request.data.get("style_config")
        config = request.data.get("config")
        label_overrides = request.data.get("label_overrides")
        new_cols = request.data.get("new_custom_columns") or []
        updated_cols = request.data.get("updated_custom_columns") or []

        cfg = config if config is not None else (block.config or {})
        table_code = cfg.get("table_code") or cfg.get("code") or block.code.lower()
        existing_count = CustomColumn.objects.filter(
            template_id=block.template_id, table_code=table_code, is_active=True
        ).count()

        if existing_count + len(new_cols) > 10:
            return Response({"err_msg": "Vượt quá giới hạn 10 cột tùy biến cho mỗi bảng."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                if style_config is not None:
                    block.style_config = style_config
                if config is not None:
                    block.config = self._sync_schedule_activity_types(config, table_code)
                block.save()

                if label_overrides is not None:
                    self._save_block_label_overrides(block, table_code, label_overrides)

                self._clear_stale_draft_overrides(block, cfg)

                updated = self._update_batch_custom_columns(block.template_id, updated_cols)
                created = self._create_batch_custom_columns(block.template_id, table_code, existing_count, new_cols)

            return Response({
                "block": TemplateBlockSerializer(block).data,
                "block_layout": block.template.block_layout,
                "created_custom_columns": created,
                "updated_custom_columns": updated,
            }, status=status.HTTP_200_OK)
        except ValueError as val_err:
            return Response({"err_msg": str(val_err)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception:
            logger.exception("Batch save failed for block %s", block.id)
            return Response({"err_msg": "Không thể lưu."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class CustomColumnView(viewsets.ModelViewSet):
    queryset = CustomColumn.objects.all()
    serializer_class = CustomColumnSerializer
    permission_classes = [perms.IsSpecialist | perms.IsAdmin]

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [permissions.IsAuthenticated()]
        return [(perms.IsSpecialist | perms.IsAdmin)()]

    def get_queryset(self):
        qs = CustomColumn.objects.filter(is_active=True)
        template_id = self.request.query_params.get('template_id')
        table_code = self.request.query_params.get('table_code')
        if template_id:
            qs = qs.filter(template_id=template_id)
        if table_code:
            qs = qs.filter(table_code=table_code)
        return qs.order_by('table_code', 'position')

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=['is_active'])

    def perform_update(self, serializer):
        serializer.save()
