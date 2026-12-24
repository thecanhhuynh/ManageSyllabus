"""Management command tạo/dọn dữ liệu clone từ Template 1 & Syllabus 1 cho k6 SSE."""
import copy
import json
import secrets
from datetime import timedelta
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from oauth2_provider.models import AccessToken, get_application_model

from syllabuses.models import (
    Assessment,
    CourseLearningOutcome,
    CourseObjective,
    CustomColumn,
    Lecturer,
    MainSection,
    Method,
    Notification,
    ReferenceSubSection,
    SelectionSubSection,
    SubSection,
    Syllabus,
    SyllabusLearningMaterial,
    TableSubSection,
    TeachingSession,
    TemplateBlock,
    TemplateSyllabus,
    TextSubSection,
    User,
)

PERF_USER_PREFIX = "perf_sse_vu_"
PERF_SPECIALIST_USERNAME = "perf_sse_specialist"
PERF_TEMPLATE_NAME = "Perf SSE Benchmark Template"
PERF_APP_NAME = "PerfSseLoadTestApp"


class Command(BaseCommand):
    """Tạo hoặc xóa dữ liệu benchmark clone từ Template id=1 và Syllabus id=1."""

    help = "Tao hoac xoa OAuth2 tokens va du lieu clone tu Template 1 & Syllabus 1."

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=50, help="So luong VU tokens.")
        parser.add_argument(
            "--hours", type=int, default=12, help="Thoi han hieu luc token (gio)."
        )
        parser.add_argument(
            "--output",
            type=str,
            default="perf_sse_tokens.json",
            help="Duong dan file JSON xuat tokens cho k6.",
        )
        parser.add_argument(
            "--with-realistic-data",
            action="store_true",
            help="Clone du lieu quan he day du tu Template mau va Syllabus mau.",
        )
        parser.add_argument("--source-template-id", type=int, default=1)
        parser.add_argument("--source-syllabus-id", type=int, default=1)
        parser.add_argument("--total-syllabuses", type=int, default=100)
        parser.add_argument("--syllabuses-per-user", type=int, default=20)
        parser.add_argument("--notifications-per-user", type=int, default=20)
        parser.add_argument("--cleanup", action="store_true")

    def handle(self, *args, **options):
        if options["cleanup"]:
            self._cleanup()
            return
        self._seed(options)

    def _cleanup(self):
        """Dọn sạch toàn bộ dữ liệu benchmark (không đụng Template 1 / Syllabus 1 gốc)."""
        Application = get_application_model()
        deleted_tokens, _ = AccessToken.objects.filter(
            application__name=PERF_APP_NAME
        ).delete()
        deleted_syl, _ = Syllabus.objects.filter(
            template__name=PERF_TEMPLATE_NAME
        ).delete()
        Notification.objects.filter(
            recipient__username__startswith=PERF_USER_PREFIX
        ).delete()
        TemplateSyllabus.objects.filter(name=PERF_TEMPLATE_NAME).delete()
        deleted_users, _ = User.objects.filter(
            username__startswith=PERF_USER_PREFIX
        ).delete()
        User.objects.filter(username=PERF_SPECIALIST_USERNAME).delete()
        Application.objects.filter(name=PERF_APP_NAME).delete()
        self.stdout.write(
            self.style.SUCCESS(
                f"Da don sach {deleted_users} users, {deleted_tokens} tokens, {deleted_syl} syllabus-related rows."
            )
        )

    def _seed(self, options: dict):
        count = options["count"]
        expires = timezone.now() + timedelta(hours=options["hours"])
        output_path = Path(options["output"])

        app = self._get_or_create_oauth_app()
        _, specialist_token = self._ensure_user_token(
            PERF_SPECIALIST_USERNAME, "specialist", app, expires, "Chuyên viên", "Perf"
        )
        src_template = TemplateSyllabus.objects.get(pk=options["source_template_id"])
        template = self._clone_template(src_template)

        vu_users, vu_tokens = [], []
        for idx in range(1, count + 1):
            user, tok = self._ensure_user_token(
                f"{PERF_USER_PREFIX}{idx:04d}",
                "lecturer",
                app,
                expires,
                "Giảng viên Perf",
                f"{idx:04d}",
            )
            vu_users.append(user)
            vu_tokens.append(tok)

        user_syllabuses = [[] for _ in vu_users]
        if options["with_realistic_data"]:
            src_syllabus = Syllabus.objects.select_related(
                "subject", "faculty"
            ).get(pk=options["source_syllabus_id"])
            user_syllabuses = self._seed_cloned_syllabuses(
                vu_users,
                template,
                src_syllabus,
                options["total_syllabuses"],
                options["syllabuses_per_user"],
                options["notifications_per_user"],
            )

        output_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "generated_at": timezone.now().isoformat(),
            "template_id": template.id,
            "specialist_token": specialist_token,
            "template_block_layout": template.block_layout or {},
            "tokens": vu_tokens,
            "user_syllabuses": user_syllabuses,
            "syllabus_ids": [sid for group in user_syllabuses for sid in group],
        }
        output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        total_syl = len(payload["syllabus_ids"])
        self.stdout.write(
            self.style.SUCCESS(
                f"Da clone {total_syl} syllabuses (tu Syllabus #{options['source_syllabus_id']}) "
                f"va Template #{template.id} (tu Template #{src_template.id}) cho {count} VUs."
            )
        )

    @staticmethod
    def _get_or_create_oauth_app():
        Application = get_application_model()
        app, _ = Application.objects.get_or_create(
            name=PERF_APP_NAME,
            defaults={
                "client_type": Application.CLIENT_CONFIDENTIAL,
                "authorization_grant_type": Application.GRANT_PASSWORD,
            },
        )
        return app

    @staticmethod
    def _clone_template(src: TemplateSyllabus) -> TemplateSyllabus:
        """Clone cấu hình Template mẫu (block_layout, header/footer, blocks, custom cols)."""
        TemplateSyllabus.objects.filter(name=PERF_TEMPLATE_NAME).delete()
        cloned = TemplateSyllabus.objects.create(
            name=PERF_TEMPLATE_NAME,
            version=f"{src.version}-perf",
            is_active=True,
            block_layout=copy.deepcopy(src.block_layout),
        )
        TemplateBlock.objects.bulk_create([
            TemplateBlock(
                template=cloned,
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
        CustomColumn.objects.bulk_create([
            CustomColumn(
                template=cloned,
                table_code=c.table_code,
                column_key=c.column_key,
                column_label=c.column_label,
                position=c.position,
                is_active=c.is_active,
            )
            for c in CustomColumn.objects.filter(template=src)
        ])
        return cloned

    def _seed_cloned_syllabuses(
        self,
        users: list[User],
        template: TemplateSyllabus,
        src: Syllabus,
        total_syllabuses: int,
        per_user: int,
        notif_per_user: int,
    ) -> list[list[int]]:
        """Deep-clone Syllabus mẫu, phân công đúng per_user đề cương/giảng viên (đủ 100%)."""
        src_bundle = self._load_source_syllabus_bundle(src)
        Notification.objects.filter(recipient__in=users).delete()

        user_syllabuses: list[list[int]] = [[] for _ in users]
        remaining = max(0, total_syllabuses)
        created_total = 0
        for u_idx, user in enumerate(users):
            with transaction.atomic():
                lec, _ = Lecturer.objects.get_or_create(
                    user=user, defaults={"faculty": src.faculty, "room": "P.501"}
                )
                if remaining <= 0:
                    continue
                assign_count = min(per_user, remaining)
                for idx in range(1, assign_count + 1):
                    new_syl = self._clone_single_syllabus(
                        src, src_bundle, template, lec, idx
                    )
                    user_syllabuses[u_idx].append(new_syl.id)
                remaining -= assign_count
                created_total += assign_count
            if (u_idx + 1) % 10 == 0 or remaining == 0:
                self.stdout.write(
                    f"  -> Da clone {created_total}/{total_syllabuses} syllabuses ({u_idx + 1}/{len(users)} users)..."
                )

        self._bulk_create_notifications(users, user_syllabuses, notif_per_user)
        return user_syllabuses

    @staticmethod
    def _load_source_syllabus_bundle(src: Syllabus) -> dict:
        """Tải sẵn toàn bộ quan hệ của Syllabus mẫu 1 lần để clone nhanh trong bộ nhớ."""
        mains = list(MainSection.objects.filter(syllabus=src).order_by("position"))
        subs_by_main = {}
        for main in mains:
            subs = list(SubSection.objects.filter(main_section=main).order_by("position"))
            typed_subs = []
            for sub in subs:
                entry = {"sub": sub, "kind": "base", "extra": None}
                if hasattr(sub, "textsubsection"):
                    entry = {"sub": sub, "kind": "text", "extra": sub.textsubsection}
                elif hasattr(sub, "selectionsubsection"):
                    sel = sub.selectionsubsection
                    entry = {
                        "sub": sub,
                        "kind": "selection",
                        "extra": (sel, list(sel.selected_values.values_list("id", flat=True))),
                    }
                elif hasattr(sub, "tablesubsection"):
                    entry = {"sub": sub, "kind": "table", "extra": sub.tablesubsection}
                elif hasattr(sub, "referencesubsection"):
                    entry = {"sub": sub, "kind": "reference", "extra": sub.referencesubsection}
                typed_subs.append(entry)
            subs_by_main[main.id] = typed_subs

        objectives = [
            (obj, list(CourseLearningOutcome.objects.filter(course_objective=obj).order_by("position")))
            for obj in CourseObjective.objects.filter(syllabus=src).order_by("position")
        ]
        assessments = [
            (a, list(Method.objects.filter(assessment=a)))
            for a in Assessment.objects.filter(syllabus=src)
        ]
        sessions = list(TeachingSession.objects.filter(syllabus=src).order_by("session_no"))
        materials = list(SyllabusLearningMaterial.objects.filter(syllabus=src))
        programs = list(src.training_programs.values_list("id", flat=True))
        return {
            "mains": mains,
            "subs_by_main": subs_by_main,
            "objectives": objectives,
            "assessments": assessments,
            "sessions": sessions,
            "materials": materials,
            "programs": programs,
        }

    def _clone_single_syllabus(
        self,
        src: Syllabus,
        bundle: dict,
        template: TemplateSyllabus,
        lecturer: Lecturer,
        idx: int,
    ) -> Syllabus:
        new_syl = Syllabus.objects.create(
            name=f"{src.name} [{lecturer.user.username} #{idx}]",
            subject=src.subject,
            lecturer=lecturer,
            faculty=src.faculty,
            template=template,
            status="Draft",
        )
        if bundle["programs"]:
            new_syl.training_programs.set(bundle["programs"])

        self._clone_sections(new_syl, bundle)
        self._clone_academic_relations(new_syl, bundle)
        return new_syl

    @staticmethod
    def _clone_sections(new_syl: Syllabus, bundle: dict) -> None:
        for main in bundle["mains"]:
            new_main = MainSection.objects.create(
                syllabus=new_syl, code=main.code, name=main.name, position=main.position
            )
            for item in bundle["subs_by_main"].get(main.id, []):
                sub, kind, extra = item["sub"], item["kind"], item["extra"]
                common = {
                    "main_section": new_main,
                    "code": sub.code,
                    "name": sub.name,
                    "type": sub.type,
                    "position": sub.position,
                }
                if kind == "text":
                    TextSubSection.objects.create(
                        **common,
                        content=extra.content,
                        display_mode=extra.display_mode,
                        place_holder=extra.place_holder,
                    )
                elif kind == "selection":
                    sel_obj, val_ids = extra
                    created_sel = SelectionSubSection.objects.create(
                        **common, attribute_group_id=sel_obj.attribute_group_id
                    )
                    if val_ids:
                        created_sel.selected_values.set(val_ids)
                elif kind == "table":
                    TableSubSection.objects.create(**common, data=copy.deepcopy(extra.data))
                elif kind == "reference":
                    ReferenceSubSection.objects.create(**common)
                else:
                    SubSection.objects.create(**common)

    @staticmethod
    def _clone_academic_relations(new_syl: Syllabus, bundle: dict) -> None:
        for obj, clos in bundle["objectives"]:
            new_obj = CourseObjective.objects.create(
                syllabus=new_syl, content=obj.content, position=obj.position
            )
            CourseLearningOutcome.objects.bulk_create([
                CourseLearningOutcome(
                    course_objective=new_obj, content=c.content, position=c.position
                )
                for c in clos
            ])
        for assess, methods in bundle["assessments"]:
            new_assess = Assessment.objects.create(
                syllabus=new_syl, type_assessment_id=assess.type_assessment_id
            )
            Method.objects.bulk_create([
                Method(
                    assessment=new_assess, name=m.name, time=m.time, weight=m.weight
                )
                for m in methods
            ])
        TeachingSession.objects.bulk_create([
            TeachingSession(
                syllabus=new_syl,
                schedule_group_id=ts.schedule_group_id,
                session_no=ts.session_no,
                content=ts.content,
            )
            for ts in bundle["sessions"]
        ])
        SyllabusLearningMaterial.objects.bulk_create([
            SyllabusLearningMaterial(
                syllabus=new_syl,
                learning_material_id=mat.learning_material_id,
                type_material_id=mat.type_material_id,
            )
            for mat in bundle["materials"]
        ])

    @staticmethod
    def _bulk_create_notifications(
        users: list[User], user_syllabuses: list[list[int]], per_user: int
    ) -> None:
        if per_user <= 0:
            return
        rows = [
            Notification(
                recipient=user,
                message=f"Thông báo lịch sử #{idx} cho đề cương của {user.username}.",
                redirect_url=f"/syllabuses/{(owned[0] if owned else 1)}",
                is_read=(idx > 5),
            )
            for user, owned in zip(users, user_syllabuses)
            for idx in range(1, per_user + 1)
        ]
        Notification.objects.bulk_create(rows)

    @staticmethod
    def _ensure_user_token(
        username: str,
        role: str,
        app,
        expires,
        last_name: str = "Giảng viên",
        first_name: str = "Perf",
    ) -> tuple[User, str]:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                "email": f"{username}@perf.local",
                "user_role": role,
                "is_active": True,
                "last_name": last_name,
                "first_name": first_name,
            },
        )
        if created:
            user.set_password("PerfTest123!")
            user.save(update_fields=["password"])
        elif not user.first_name or not user.last_name:
            user.last_name = last_name
            user.first_name = first_name
            user.save(update_fields=["last_name", "first_name"])

        AccessToken.objects.filter(user=user, application=app).delete()
        token_str = f"perf_{secrets.token_urlsafe(24)}"
        AccessToken.objects.create(
            user=user,
            application=app,
            token=token_str,
            expires=expires,
            scope="read write",
        )
        return user, token_str
