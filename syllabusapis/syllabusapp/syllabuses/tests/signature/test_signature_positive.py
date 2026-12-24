import os
import io
import json
import zipfile
import re
import tempfile
import time
from datetime import timedelta
from unittest.mock import patch, MagicMock

from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

from django.db import DatabaseError, transaction
from django.test import TestCase, override_settings
from django.utils import timezone
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status
from rest_framework.test import APIClient
from lxml import etree

from syllabuses.models import (
    Faculty, Lecturer, TemplateBlock, TemplateSyllabus, User,
    CustomColumn, CustomColumnValue, Syllabus, Subject, Credit,
    TemplateMainSection, TemplateSubSection,
    TypeAssessment, Assessment, Method, ScheduleGroup, TeachingSession,
    CourseObjective, CourseLearningOutcome, LearningMaterial,
    TypeLearningMaterial, SyllabusLearningMaterial,
    MainSection, SubSection, TextSubSection, SelectionSubSection, TableSubSection,
    SyllabusSignature,
)
from handlers.shell_renderer import ShellDocxRenderer, _to_roman, W_NS
from handlers.preview_builder import PreviewBuilder


class HeaderFooterRendererTestCase(TestCase):
    def test_render_header_with_logo(self):
        import os
        import tempfile
        from PIL import Image
        from handlers.header_footer_renderer import HeaderFooterRenderer

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp_path = tmp.name
        try:
            img = Image.new("RGB", (20, 20), color="blue")
            img.save(tmp_path)
            doc = Document()
            renderer = HeaderFooterRenderer()
            renderer.render_header(doc, {"logo_url": tmp_path, "logo_width_pt": 60})
            drawing = doc.paragraphs[0]._p.find(f".//{{{W_NS}}}drawing")
            self.assertIsNotNone(drawing)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_render_main_line_with_full_style(self):
        from handlers.header_footer_renderer import HeaderFooterRenderer

        doc = Document()
        renderer = HeaderFooterRenderer()
        cfg = {
            "main_lines": [
                {
                    "text": "TRƯỜNG ĐẠI HỌC MỞ TP.HCM",
                    "style": {
                        "font_name": "Arial",
                        "font_size_pt": 15,
                        "bold": True,
                        "color": "#C00000",
                        "alignment": "LEFT",
                    },
                }
            ]
        }
        renderer.render_header(doc, cfg)
        target_p = next(
            p for p in doc.paragraphs if "TRƯỜNG ĐẠI HỌC MỞ TP.HCM" in p.text
        )
        color_el = target_p._p.find(f".//{{{W_NS}}}color")
        sz_el = target_p._p.find(f".//{{{W_NS}}}sz")
        self.assertIsNotNone(color_el)
        self.assertEqual(color_el.get(f"{{{W_NS}}}val"), "C00000")
        self.assertIsNotNone(sz_el)
        self.assertEqual(sz_el.get(f"{{{W_NS}}}val"), "30")

    def test_backward_compat_old_schema(self):
        from handlers.header_footer_renderer import HeaderFooterRenderer

        doc = Document()
        renderer = HeaderFooterRenderer()
        cfg = {
            "main_lines": [
                {
                    "text": "BỘ GIÁO DỤC VÀ ĐÀO TẠO",
                    "style": {"bold": True, "font_size": 12},
                }
            ]
        }
        renderer.render_header(doc, cfg)
        target_p = next(
            p for p in doc.paragraphs if "BỘ GIÁO DỤC VÀ ĐÀO TẠO" in p.text
        )
        self.assertTrue(target_p.runs[0].bold)
        sz_el = target_p._p.find(f".//{{{W_NS}}}sz")
        self.assertEqual(sz_el.get(f"{{{W_NS}}}val"), "24")

    def test_render_date_line_object_schema(self):
        from handlers.header_footer_renderer import HeaderFooterRenderer

        doc = Document()
        renderer = HeaderFooterRenderer()
        cfg = {
            "date_line": {
                "text": "TP.HCM, 2026",
                "style": {
                    "italic": False,
                    "font_size_pt": 14,
                    "alignment": "CENTER",
                    "color": "#002060",
                },
            }
        }
        renderer.render_footer(doc, cfg)
        target_p = next(p for p in doc.paragraphs if "TP.HCM, 2026" in p.text)
        color_el = target_p._p.find(f".//{{{W_NS}}}color")
        self.assertFalse(target_p.runs[0].italic)
        self.assertIsNotNone(color_el)
        self.assertEqual(color_el.get(f"{{{W_NS}}}val"), "002060")

    def test_render_signature_table_with_style(self):
        from handlers.header_footer_renderer import HeaderFooterRenderer

        doc = Document()
        renderer = HeaderFooterRenderer()
        cfg = {
            "signature_table": {
                "columns": [
                    {
                        "name": "TS. Trương Hoàng Vinh",
                        "name_style": {"color": "#C00000", "bold": True},
                    }
                ]
            }
        }
        renderer.render_footer(doc, cfg)
        tbl = doc.tables[0]
        cell = tbl.rows[0].cells[0]
        p_name = next(p for p in cell.paragraphs if "Trương Hoàng Vinh" in p.text)
        color_el = p_name._p.find(f".//{{{W_NS}}}color")
        self.assertIsNotNone(color_el)
        self.assertEqual(color_el.get(f"{{{W_NS}}}val"), "C00000")



class DigitalSignatureTestCase(TestCase):
    def setUp(self):
        self.faculty = Faculty.objects.create(name="Khoa Công nghệ Thông tin")
        self.user_gv = User.objects.create_user(
            username="gv_test", password="password", first_name="Thành", last_name="Dương Hữu"
        )
        self.lecturer_gv = Lecturer.objects.create(
            user=self.user_gv, faculty=self.faculty, faculty_role=Lecturer.FacultyRole.LECTURER
        )
        self.user_dean = User.objects.create_user(
            username="dean_test", password="password", first_name="Vinh", last_name="Trương Hoàng"
        )
        self.lecturer_dean = Lecturer.objects.create(
            user=self.user_dean, faculty=self.faculty, faculty_role=Lecturer.FacultyRole.VICE_DEAN
        )
        self.credit = Credit.objects.create(number_theory=3, number_practice=0, hour_self_study=90)
        self.subject = Subject.objects.create(code="IT101", name="Nhập môn lập trình", credit=self.credit)
        self.template = TemplateSyllabus.objects.create(name="Template CNTT", version="v1.0")
        self.syllabus = Syllabus.objects.create(
            name="Đề cương NMLT", subject=self.subject, faculty=self.faculty,
            lecturer=self.lecturer_gv, template=self.template, status="draft"
        )
    def _make_complete_syllabus(self, syllabus):
        ta, _ = TypeAssessment.objects.get_or_create(name="Đánh giá quá trình")
        ass = Assessment.objects.create(syllabus=syllabus, type_assessment=ta)
        Method.objects.create(assessment=ass, weight=100, name="Kiểm tra cuối kỳ")
        sg, _ = ScheduleGroup.objects.get_or_create(name="Nhóm 1")
        TeachingSession.objects.create(syllabus=syllabus, schedule_group=sg, session_no=1, content="Bài 1")
        co = CourseObjective.objects.create(syllabus=syllabus, content="Mục tiêu 1", position=1)
        CourseLearningOutcome.objects.create(course_objective=co, content="Chuẩn đầu ra 1", position=1)
        lm, _ = LearningMaterial.objects.get_or_create(name="Tài liệu tham khảo 1")
        tm, _ = TypeLearningMaterial.objects.get_or_create(name="Giáo trình chính")
        SyllabusLearningMaterial.objects.create(syllabus=syllabus, learning_material=lm, type_material=tm)
    def test_faculty_role_and_is_leader(self):
        self.assertFalse(self.lecturer_gv.is_leader)
        self.assertTrue(self.lecturer_dean.is_leader)

    def test_permission_can_sign(self):
        self._make_complete_syllabus(self.syllabus)
        from services.syllabus.signature_service import SignatureService
        allowed, _ = SignatureService.can_sign(self.user_gv, self.syllabus, "lecturer")
        self.assertTrue(allowed)

        allowed, _ = SignatureService.can_sign(self.user_dean, self.syllabus, "lecturer")
        self.assertFalse(allowed)

        allowed, _ = SignatureService.can_sign(self.user_dean, self.syllabus, "faculty_dean")
        self.assertTrue(allowed)

        allowed, _ = SignatureService.can_sign(self.user_gv, self.syllabus, "faculty_dean")
        self.assertFalse(allowed)

    def test_sign_syllabus_workflow(self):
        self._make_complete_syllabus(self.syllabus)
        from services.syllabus.signature_service import SignatureService
        sample_b64 = (
            "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
        )

        sig, err = SignatureService.sign_syllabus(
            self.user_gv, self.syllabus, "lecturer", image_raw=sample_b64
        )
        self.assertIsNotNone(sig)
        self.assertEqual(sig.signer_name, "Dương Hữu Thành")
        self.assertEqual(sig.signer_title, "GIẢNG VIÊN BIÊN SOẠN")
        self.syllabus.refresh_from_db()
        self.assertEqual(self.syllabus.status, Syllabus.Status.SUBMITTED)

        sig_dean, err = SignatureService.sign_syllabus(
            self.user_dean, self.syllabus, "faculty_dean", image_raw=sample_b64
        )
        self.assertIsNotNone(sig_dean)
        self.assertEqual(sig_dean.signer_name, "Trương Hoàng Vinh")
        self.assertEqual(sig_dean.signer_title, "PHÓ TRƯỞNG KHOA CÔNG NGHỆ THÔNG TIN")
        self.syllabus.refresh_from_db()
        self.assertEqual(self.syllabus.status, Syllabus.Status.APPROVED)

    def test_render_docx_with_signature(self):
        from services.syllabus.signature_service import SignatureService
        sample_b64 = (
            "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
        )
        SignatureService.sign_syllabus(self.user_gv, self.syllabus, "lecturer", image_raw=sample_b64)

        from handlers.header_footer_renderer import HeaderFooterRenderer
        from docx import Document
        doc = Document()
        renderer = HeaderFooterRenderer()
        renderer.render_footer(doc, config={}, syllabus=self.syllabus)
        self.assertEqual(len(doc.tables), 1)
        tbl = doc.tables[0]
        self.assertTrue(len(tbl.rows[0].cells) >= 2)

    def test_api_sign_and_get_signatures(self):
        self._make_complete_syllabus(self.syllabus)
        client = APIClient()
        client.force_authenticate(user=self.user_gv)
        sample_b64 = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="

        res = client.post(f"/syllabuses/{self.syllabus.id}/sign/", {
            "role": "lecturer",
            "signature_image": sample_b64
        }, format="json")
        self.assertEqual(res.status_code, 200)

        res_list = client.get(f"/syllabuses/{self.syllabus.id}/signatures/")
        self.assertEqual(res_list.status_code, 200)
        self.assertEqual(len(res_list.data), 1)

        # Dean signs
        client.force_authenticate(user=self.user_dean)
        res_dean = client.post(f"/syllabuses/{self.syllabus.id}/sign/", {
            "role": "faculty_dean",
            "signature_image": sample_b64
        }, format="json")
        self.assertEqual(res_dean.status_code, 200)

        res_detail = client.get(f"/syllabuses/{self.syllabus.id}/")
        self.assertEqual(res_detail.status_code, 200)
        self.assertEqual(len(res_detail.data["signatures"]), 2)
        self.assertEqual(res_detail.data["status"], Syllabus.Status.APPROVED)

    def test_api_user_signature(self):
        client = APIClient()
        client.force_authenticate(user=self.user_gv)
        sample_b64 = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="

        res_post = client.post("/users/signature/", {
            "signature_image": sample_b64
        }, format="json")
        self.assertEqual(res_post.status_code, 200)
        self.assertIsNotNone(res_post.data.get("signature_url"))

        res_get = client.get("/users/signature/")
        self.assertEqual(res_get.status_code, 200)
        self.assertIsNotNone(res_get.data.get("signature_url"))
        self.assertEqual(res_get.data.get("faculty_role"), "lecturer")

    def test_syllabus_basic_serializer_approval_sync(self):
        from syllabuses.serializer import SyllabusBasicSerializer
        self.syllabus.status = "Approved"
        self.syllabus.approved_by = self.user_dean
        self.syllabus.save()
        data = SyllabusBasicSerializer(self.syllabus).data
        self.assertEqual(data["status"], "Approved")
        self.assertTrue(data["is_approved"])
        self.assertEqual(data["approved_by_name"], "Trương Hoàng Vinh")

    def test_unapprove_syllabus_api(self):
        client = APIClient()
        self.syllabus.status = "Approved"
        self.syllabus.approved_by = self.user_dean
        self.syllabus.save()

        # Non-leader cannot unapprove
        client.force_authenticate(user=self.user_gv)
        res_fail = client.post(f"/syllabuses/{self.syllabus.id}/unapprove/")
        self.assertEqual(res_fail.status_code, 403)

        # Faculty leader can unapprove
        client.force_authenticate(user=self.user_dean)
        res_ok = client.post(f"/syllabuses/{self.syllabus.id}/unapprove/")
        self.assertEqual(res_ok.status_code, 200)
        self.syllabus.refresh_from_db()
        self.assertEqual(self.syllabus.status, Syllabus.Status.DRAFT)
        self.assertIsNone(self.syllabus.approved_by)
        self.assertFalse(self.syllabus.is_approved)

    def test_update_faculty_role_via_serializer(self):
        from syllabuses.serializer import UserDetailSerializer
        serializer = UserDetailSerializer(self.user_gv, data={"faculty_role": "dean"}, partial=True)
        self.assertTrue(serializer.is_valid())
        serializer.save()
        self.lecturer_gv.refresh_from_db()
        self.assertEqual(self.lecturer_gv.faculty_role, Lecturer.FacultyRole.DEAN)
        self.assertTrue(self.lecturer_gv.is_leader)

    def test_export_docx_signature_and_names_when_approved(self):
        import io
        from PIL import Image
        from docx import Document
        from django.core.files.uploadedfile import SimpleUploadedFile
        from handlers.header_footer_renderer import HeaderFooterRenderer

        img = Image.new("RGB", (10, 10), color="white")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        png_content = buf.getvalue()

        self.lecturer_gv.signature_image = SimpleUploadedFile("sig_gv.png", png_content, content_type="image/png")
        self.lecturer_gv.save()
        self.lecturer_dean.signature_image = SimpleUploadedFile("sig_dean.png", png_content, content_type="image/png")
        self.lecturer_dean.save()

        self.syllabus.status = "Approved"
        self.syllabus.approved_by = self.user_dean
        self.syllabus.save()

        cfg = {
            "footer": {
                "signature_table": {
                    "columns": [
                        {"name": "Dummy Specialist 1", "title_lines": [{"text": "OLD TITLE 1"}]},
                        {"name": "Dummy Specialist 2", "title_lines": [{"text": "OLD TITLE 2"}]}
                    ]
                }
            }
        }

        doc = Document()
        hfr = HeaderFooterRenderer()
        hfr.render_footer(doc, cfg, syllabus=self.syllabus)

        sig_tbl = doc.tables[-1]
        cell_leader = sig_tbl.rows[0].cells[0]
        cell_lec = sig_tbl.rows[0].cells[1]

        # Leader cell keeps custom title, binds real signer name and digital signature image
        self.assertIn("Trương Hoàng Vinh", cell_leader.text)
        self.assertNotIn("Dummy Specialist 1", cell_leader.text)
        self.assertIn("OLD TITLE 1", cell_leader.text)
        leader_pics = [r for p in cell_leader.paragraphs for r in p.runs if r._r.xpath('.//a:blip/@r:embed')]
        self.assertTrue(len(leader_pics) >= 1)

        # Lecturer cell keeps custom title, binds real lecturer name and digital signature image
        self.assertIn("Dương Hữu Thành", cell_lec.text)
        self.assertNotIn("Dummy Specialist 2", cell_lec.text)
        self.assertIn("OLD TITLE 2", cell_lec.text)
        lec_pics = [r for p in cell_lec.paragraphs for r in p.runs if r._r.xpath('.//a:blip/@r:embed')]
        self.assertTrue(len(lec_pics) >= 1)

    def test_export_docx_signature_unapproved_does_not_include_leader_signature(self):
        import io
        from PIL import Image
        from docx import Document
        from django.core.files.uploadedfile import SimpleUploadedFile
        from handlers.header_footer_renderer import HeaderFooterRenderer

        img = Image.new("RGB", (10, 10), color="white")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        png_content = buf.getvalue()

        self.lecturer_dean.signature_image = SimpleUploadedFile("sig_dean.png", png_content, content_type="image/png")
        self.lecturer_dean.save()

        self.syllabus.status = "Draft"
        self.syllabus.approved_by = None
        self.syllabus.save()

        doc = Document()
        hfr = HeaderFooterRenderer()
        hfr.render_footer(doc, {}, syllabus=self.syllabus)

        sig_tbl = doc.tables[-1]
        cell_leader = sig_tbl.rows[0].cells[0]
        leader_pics = [r for p in cell_leader.paragraphs for r in p.runs if r._r.xpath('.//a:blip/@r:embed')]
        self.assertEqual(len(leader_pics), 0)

    def test_export_docx_api_endpoint(self):
        client = APIClient()
        # 1. Unapproved -> 400
        self.syllabus.status = "Draft"
        self.syllabus.approved_by = None
        self.syllabus.save()

        res_unapproved = client.get(f"/export-syllabus/{self.syllabus.id}/")
        self.assertEqual(res_unapproved.status_code, 400)

        # 2. Approved -> 200
        self.syllabus.status = "Approved"
        self.syllabus.approved_by = self.user_dean
        self.syllabus.save()

        res_approved = client.get(f"/export-syllabus/{self.syllabus.id}/")
        self.assertEqual(res_approved.status_code, 200)
        self.assertEqual(
            res_approved["Content-Type"],
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )

    def test_anti_self_approval_br04(self):
        from services.syllabus.signature_service import SignatureService
        # Assign lecturer of syllabus to dean
        self.syllabus.lecturer = self.lecturer_dean
        self.syllabus.save()

        # Dean cannot sign as dean for their own syllabus
        allowed, err = SignatureService.can_sign(self.user_dean, self.syllabus, "faculty_dean")
        self.assertFalse(allowed)
        self.assertIn("BR-04", err)

        client = APIClient()
        client.force_authenticate(user=self.user_dean)
        res = client.post(f"/syllabuses/{self.syllabus.id}/approve/")
        self.assertEqual(res.status_code, 400)
        self.assertIn("BR-04", res.data.get("error", ""))

    def test_approve_requires_prerequisites(self):
        from syllabuses.models import TeachingSession, Assessment, Method, ScheduleGroup, TypeAssessment, SyllabusSignature
        client = APIClient()
        client.force_authenticate(user=self.user_dean)

        # Ensure syllabus is authored by lecturer_gv
        self.syllabus.lecturer = self.lecturer_gv
        self.syllabus.save()

        # 1. No teaching session & no assessment -> 400
        res = client.post(f"/syllabuses/{self.syllabus.id}/approve/")
        self.assertEqual(res.status_code, 400)
        self.assertIn("Kế hoạch giảng dạy", res.data.get("error", ""))

        # Create teaching session
        sg, _ = ScheduleGroup.objects.get_or_create(name="Lý thuyết")
        TeachingSession.objects.create(
            syllabus=self.syllabus,
            schedule_group=sg,
            session_no=1,
            content="Nội dung buổi 1"
        )

        # Still missing Assessment -> 400
        res2 = client.post(f"/syllabuses/{self.syllabus.id}/approve/")
        self.assertEqual(res2.status_code, 400)
        self.assertIn("Phương pháp đánh giá", res2.data.get("error", ""))

        # Create assessment without method (weight = 0) -> 400
        ta, _ = TypeAssessment.objects.get_or_create(name="Đánh giá quá trình")
        assessment = Assessment.objects.create(
            syllabus=self.syllabus,
            type_assessment=ta
        )
        res3 = client.post(f"/syllabuses/{self.syllabus.id}/approve/")
        self.assertEqual(res3.status_code, 400)
        self.assertIn("BR-02", res3.data.get("error", ""))

        # Create method with weight 100
        Method.objects.create(
            assessment=assessment,
            name="Thi cuối kỳ",
            weight=100
        )

        # Still missing Lecturer Signature -> 400
        res4 = client.post(f"/syllabuses/{self.syllabus.id}/approve/")
        self.assertEqual(res4.status_code, 400)
        self.assertIn("chưa ký số", res4.data.get("error", ""))

        # Add Lecturer Signature
        SyllabusSignature.objects.create(
            syllabus=self.syllabus,
            signer=self.user_gv,
            signer_name=self.user_gv.get_full_name(),
            role=SyllabusSignature.SignatureRole.LECTURER,
            status=SyllabusSignature.SignatureStatus.SIGNED,
        )

        # Now approve succeeds -> 200
        res5 = client.post(f"/syllabuses/{self.syllabus.id}/approve/")
        self.assertEqual(res5.status_code, 200)
        self.syllabus.refresh_from_db()
        self.assertEqual(self.syllabus.status, Syllabus.Status.APPROVED)

    def test_bulk_update_deadlines_duration_minimum(self):
        client = APIClient()
        # Admin or specialist is needed
        admin_user = User.objects.create_superuser(
            username="admin_test_dl",
            password="AdminPassword123!",
            email="admin_dl@ou.edu.vn"
        )
        client.force_authenticate(user=admin_user)

        # < 3 days -> 400
        res_fail = client.patch("/syllabuses/bulk-update-deadlines/", {
            "ids": [self.syllabus.id],
            "start_date": "2026-11-10T08:00:00",
            "end_date": "2026-11-11T08:00:00"
        }, format="json")
        self.assertEqual(res_fail.status_code, 400)
        self.assertIn("BR-03", res_fail.data.get("err_msg", ""))

        # >= 3 days -> 200
        res_ok = client.patch("/syllabuses/bulk-update-deadlines/", {
            "ids": [self.syllabus.id],
            "start_date": "2026-11-10T08:00:00",
            "end_date": "2026-11-14T08:00:00"
        }, format="json")
        self.assertEqual(res_ok.status_code, 200)

    def test_change_password_api(self):
        client = APIClient()
        client.force_authenticate(user=self.user_gv)

        # 1. Wrong old password -> 400
        res1 = client.post("/users/change-password/", {
            "old_password": "WrongPassword123!",
            "new_password": "NewValidPassword123!"
        }, format="json")
        self.assertEqual(res1.status_code, 400)
        self.assertIn("không chính xác", res1.data.get("error", ""))

        # 2. Same password -> 400
        res2 = client.post("/users/change-password/", {
            "old_password": "password",
            "new_password": "password"
        }, format="json")
        self.assertEqual(res2.status_code, 400)
        self.assertIn("trùng", res2.data.get("error", ""))

        # 3. Success -> 200
        res3 = client.post("/users/change-password/", {
            "old_password": "password",
            "new_password": "NewStrongPass123!"
        }, format="json")
        self.assertEqual(res3.status_code, 200)

        # Verify password changed
        self.user_gv.refresh_from_db()
        self.assertTrue(self.user_gv.check_password("NewStrongPass123!"))

    def test_role_elevation_prevented(self):
        from syllabuses.serializer import UserDetailSerializer
        from rest_framework.exceptions import ValidationError
        from unittest.mock import MagicMock

        # Non-admin request context
        mock_request = MagicMock()
        mock_request.user = self.user_gv

        serializer = UserDetailSerializer(
            instance=self.user_gv,
            data={"user_role": "admin"},
            partial=True,
            context={"request": mock_request}
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("user_role", serializer.errors)

    def test_major_code_validation(self):
        from syllabuses.serializer import MajorSerializer
        serializer = MajorSerializer(data={
            "name": "Chuyên ngành Test",
            "code": "invalid code!",
            "faculty": {"id": self.faculty.id, "name": self.faculty.name}
        })
        self.assertFalse(serializer.is_valid())
        self.assertIn("code", serializer.errors)

    def test_training_program_academic_year_validation(self):
        from syllabuses.serializer import TrainingProgramSerializer
        from syllabuses.models import Major
        major, _ = Major.objects.get_or_create(
            code="CNTT",
            defaults={"name": "Công nghệ thông tin", "faculty": self.faculty}
        )
        serializer = TrainingProgramSerializer(data={
            "name": "CTĐT Sai Năm",
            "academic_year": 1999,
            "major": {
                "id": major.id,
                "name": major.name,
                "code": major.code,
                "faculty": {"id": self.faculty.id, "name": self.faculty.name}
            }
        })
        self.assertFalse(serializer.is_valid())
        self.assertIn("academic_year", serializer.errors)

    def test_upload_docx_security_validation(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        client = APIClient()
        admin_user = User.objects.create_superuser(
            username="admin_docx_test",
            email="admin_docx@test.com",
            password="password"
        )
        client.force_authenticate(user=admin_user)

        # 1. Bad zip file
        bad_file = SimpleUploadedFile("test.docx", b"not a zip file", content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        res = client.post(f"/templates/{self.template.id}/upload-docx/", {"file": bad_file}, format="multipart")
        self.assertEqual(res.status_code, 400)
        self.assertIn("không phải là file DOCX hợp lệ", res.data.get("error", ""))

        # 2. Non-docx file extension
        txt_file = SimpleUploadedFile("test.txt", b"plain text", content_type="text/plain")
        res2 = client.post(f"/templates/{self.template.id}/upload-docx/", {"file": txt_file}, format="multipart")
        self.assertEqual(res2.status_code, 400)
        self.assertIn(".docx", res2.data.get("error", ""))



class HeaderFooterSignatureIntegrationTestCase(TestCase):
    """Kiểm thử tích hợp HeaderFooterRenderer và hệ thống Chữ ký điện tử."""
    def setUp(self):
        from handlers.header_footer_renderer import HeaderFooterRenderer
        self.renderer = HeaderFooterRenderer()
        self.faculty = Faculty.objects.create(name="Khoa CNTT Sig Test")
        self.u_gv = User.objects.create_user(
            username="gv_sig_test",
            email="gv_sig@test.com",
            password="pwd",
            first_name="Thành",
            last_name="Dương Hữu",
        )
        self.lecturer_gv, _ = Lecturer.objects.get_or_create(
            user=self.u_gv,
            defaults={"faculty": self.faculty}
        )
        self.u_dean = User.objects.create_user(
            username="dean_sig_test",
            email="dean_sig@test.com",
            password="pwd",
            first_name="Vinh",
            last_name="Trương Hoàng",
        )
        self.lecturer_dean, _ = Lecturer.objects.get_or_create(
            user=self.u_dean,
            defaults={"faculty": self.faculty, "faculty_role": "dean"}
        )
        self.credit = Credit.objects.create(number_theory=2, number_practice=1, hour_self_study=6)
        self.subject = Subject.objects.create(
            name="CTDL & GT Sig", code="IT_SIG_101", credit=self.credit
        )
        self.template = TemplateSyllabus.objects.create(name="Template 2027 Sig Test")
        self.syllabus = Syllabus.objects.create(
            name="Đề cương CTDL Sig Test",
            subject=self.subject,
            template=self.template,
            faculty=self.faculty,
            lecturer=self.lecturer_gv,
            status=Syllabus.Status.DRAFT,
        )
    def test_date_line_formatting_unapproved(self):
        text = "Thành phố Hồ Chí Minh, ngày {DD} tháng {MM} năm {YYYY}"
        formatted = self.renderer._format_date_text(text, self.syllabus)
        self.assertNotIn("{DD}", formatted)
        self.assertNotIn("{MM}", formatted)
        self.assertNotIn("{YYYY}", formatted)
        self.assertIn("Thành phố Hồ Chí Minh, ngày", formatted)

    def test_date_line_formatting_approved(self):
        from django.utils import timezone
        import datetime
        self.syllabus.status = Syllabus.Status.APPROVED
        self.syllabus.approved_by = self.u_dean
        self.syllabus.approved_date = timezone.make_aware(datetime.datetime(2026, 11, 20, 10, 30))
        self.syllabus.save()

        text = "Thành phố Hồ Chí Minh, ngày 15 tháng 09 năm 2023"
        formatted = self.renderer._format_date_text(text, self.syllabus)
        self.assertEqual(formatted, "Thành phố Hồ Chí Minh, ngày 20 tháng 11 năm 2026")

    def test_date_line_formatting_custom_tokens(self):
        from django.utils import timezone
        import datetime
        self.syllabus.status = Syllabus.Status.APPROVED
        self.syllabus.approved_by = self.u_dean
        self.syllabus.approved_date = timezone.make_aware(datetime.datetime(2026, 11, 20, 10, 30))
        self.syllabus.save()

        text1 = "Hà Nội, ngày {DD} tháng {MM} năm {YYYY}"
        self.assertEqual(self.renderer._format_date_text(text1, self.syllabus), "Hà Nội, ngày 20 tháng 11 năm 2026")

        text2 = "Ngày {DD}/{MM}/{YYYY}"
        self.assertEqual(self.renderer._format_date_text(text2, self.syllabus), "Ngày 20/11/2026")

        text3 = "Ban hành: DD/MM/YYYY"
        self.assertEqual(self.renderer._format_date_text(text3, self.syllabus), "Ban hành: 20/11/2026")

    def test_validate_date_line(self):
        from handlers.header_footer_validator import validate_date_line

        # Hợp lệ
        ok, _ = validate_date_line("TP.HCM, ngày {DD} tháng {MM} năm {YYYY}")
        self.assertTrue(ok)
        ok, _ = validate_date_line("{DD}/{MM}/{YYYY}")
        self.assertTrue(ok)
        ok, _ = validate_date_line("")
        self.assertTrue(ok)

        # Thiếu mốc
        ok, err = validate_date_line("Ngày {DD} tháng {MM}")
        self.assertFalse(ok)
        self.assertIn("{YYYY}", err)

        # Cú pháp ngoặc sai
        ok, err = validate_date_line("Ngày {DD tháng {MM} năm {YYYY}")
        self.assertFalse(ok)

        # Thẻ lạ không hợp lệ
        ok, err = validate_date_line("Ngày {DD} tháng {MM} năm {YY}")
        self.assertFalse(ok)
        self.assertIn("{YY}", err)

        # Trùng lặp thẻ
        ok, err = validate_date_line("Ngày {DD} {DD} tháng {MM} năm {YYYY}")
        self.assertFalse(ok)
        self.assertIn("DD", err)

    def test_signature_table_role_resolution(self):
        doc = Document()
        config = {
            "footer": {
                "date_line": {"text": "TP.HCM, ngày 01 tháng 01 năm 2026"},
                "signature_table": {
                    "columns": [
                        {
                            "role_key": "faculty_dean",
                            "title_lines": [{"text": "LÃNH ĐẠO KHOA"}, {"text": "DEPUTY DEAN"}],
                            "name": "Dean Mẫu",
                        },
                        {
                            "role_key": "lecturer",
                            "title_lines": [{"text": "GIẢNG VIÊN"}, {"text": ""}],
                            "name": "GV Mẫu",
                        },
                        {"role_key": "custom", "title_lines": [{"text": "NGƯỜI LẬP"}], "name": "Tùy Biến Cố Định"},
                    ]
                }
            }
        }
        self.renderer.render_footer(doc, config=config, syllabus=self.syllabus)
        tables = doc.tables
        self.assertEqual(len(tables), 1)
        row = tables[0].rows[0]
        self.assertEqual(len(row.cells), 3)

        self.assertIn("LÃNH ĐẠO KHOA", row.cells[0].text)
        self.assertIn("DEPUTY DEAN", row.cells[0].text)
        self.assertIn("Trương Hoàng Vinh", row.cells[0].text)
        self.assertIn("GIẢNG VIÊN", row.cells[1].text)
        self.assertNotIn("ACADEMIC", row.cells[1].text)
        self.assertIn("Dương Hữu Thành", row.cells[1].text)
        self.assertIn("NGƯỜI LẬP", row.cells[2].text)
        self.assertIn("Tùy Biến Cố Định", row.cells[2].text)

    def test_signature_snapshot_priority(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from syllabuses.models import SyllabusSignature
        dummy_img = SimpleUploadedFile("sig.png", b"\x89PNG\r\n\x1a\nfakecontent", content_type="image/png")

        self.assertIsNone(
            self.renderer._get_sig_img_path(self.lecturer_dean, check_approved=True, syllabus=self.syllabus, role="faculty_dean")
        )

        sig = SyllabusSignature.objects.create(
            syllabus=self.syllabus,
            role="lecturer",
            signer=self.u_gv,
            status=SyllabusSignature.SignatureStatus.SIGNED,
            signature_image=dummy_img,
        )
        img_path = self.renderer._get_sig_img_path(self.lecturer_gv, check_approved=False, syllabus=self.syllabus, role="lecturer")
        self.assertIsNotNone(img_path)
        self.assertEqual(img_path, sig.signature_image.path)

    def test_resign_cleans_up_replaced_signature_file_and_isolates_media_root(self):
        from django.conf import settings
        from django.core.files.uploadedfile import SimpleUploadedFile
        from services.syllabus.signature_service import SignatureService
        from syllabuses.models import SyllabusSignature

        real_media = settings.BASE_DIR / "media"
        self.assertNotEqual(os.path.normpath(str(settings.MEDIA_ROOT)), os.path.normpath(str(real_media)))

        first_img = SimpleUploadedFile("first_sig.png", b"\x89PNG\r\n\x1a\nfirst", content_type="image/png")
        second_img = SimpleUploadedFile("second_sig.png", b"\x89PNG\r\n\x1a\nsecond", content_type="image/png")
        with patch.object(SignatureService, "can_sign", return_value=(True, "")):
            sig1, err1 = SignatureService.sign_syllabus(
                self.u_gv, self.syllabus, SyllabusSignature.SignatureRole.LECTURER, image_raw=first_img
            )
            self.assertEqual(err1, "")
            first_path = sig1.signature_image.path
            self.assertTrue(os.path.exists(first_path))

            sig2, err2 = SignatureService.sign_syllabus(
                self.u_gv, self.syllabus, SyllabusSignature.SignatureRole.LECTURER, image_raw=second_img
            )
            self.assertEqual(err2, "")
            self.assertTrue(os.path.exists(sig2.signature_image.path))
            self.assertFalse(os.path.exists(first_path))

    def test_template_status_property_and_serializers(self):
        from django.utils import timezone
        from syllabuses.serializer import TemplateSyllabusBasicSerializer, TemplateSyllabusSerializer

        draft_tpl = TemplateSyllabus.objects.create(name="Draft Status Tpl", version="v1")
        self.assertFalse(draft_tpl.is_published)
        self.assertEqual(draft_tpl.status, "Draft")
        self.assertEqual(TemplateSyllabusBasicSerializer(draft_tpl).data["status"], "Draft")
        self.assertEqual(TemplateSyllabusSerializer(draft_tpl).data["status"], "Draft")

        draft_tpl.layout_published_at = timezone.now()
        self.assertTrue(draft_tpl.is_published)
        self.assertEqual(draft_tpl.status, "Published")

        active_tpl = TemplateSyllabus.objects.create(name="Active Status Tpl", version="v1", is_active=True)
        self.assertTrue(active_tpl.is_published)
        self.assertEqual(active_tpl.status, "Published")
        self.assertEqual(TemplateSyllabusBasicSerializer(active_tpl).data["status"], "Published")

    def test_syllabus_signature_uses_status_without_is_active(self):
        from syllabuses.models import SyllabusSignature
        from syllabuses.serializer import SyllabusSignatureSerializer

        field_names = [f.name for f in SyllabusSignature._meta.get_fields()]
        self.assertNotIn("is_active", field_names)
        self.assertNotIn("is_active", SyllabusSignatureSerializer.Meta.fields)



