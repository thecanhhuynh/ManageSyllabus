"""Strategy Pattern đồng bộ dữ liệu các tiểu mục reference của Syllabus vào CSDL."""
from abc import ABC, abstractmethod
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from syllabuses.models import (
    Assessment,
    CloPloAssociation,
    CourseLearningOutcome,
    CourseObjective,
    Credit,
    LearningMaterial,
    Method,
    ProgrammeLearningOutcome,
    RequirementSubject,
    SyllabusLearningMaterial,
    TeachingSession,
    TeachingSessionActivity,
    TypeLearningMaterial,
    TypeRequirement,
)


class ReferenceUpdater(ABC):
    """Abstract Strategy cập nhật một loại tiểu mục reference cho đề cương."""

    @abstractmethod
    def update(self, instance, ref_data) -> None:
        """Đồng bộ dữ liệu ref_data cho đối tượng Syllabus."""


class CreditReferenceUpdater(ReferenceUpdater):
    """Cập nhật số tín chỉ lý thuyết, thực hành và giờ tự học."""

    def update(self, instance, ref_data) -> None:
        id_credit = ref_data.get("id")
        if not id_credit:
            return
        Credit.objects.filter(id=id_credit).update(
            number_theory=ref_data.get("number_theory"),
            number_practice=ref_data.get("number_practice"),
            hour_self_study=ref_data.get("hour_self_study"),
        )


class RequirementSubjectReferenceUpdater(ReferenceUpdater):
    """Kiểm tra trùng lặp và đồng bộ danh sách môn học điều kiện."""

    def update(self, instance, ref_data) -> None:
        main_subject = instance.subject
        if not main_subject:
            return

        ids_subject = self._validate_no_duplicates(ref_data)
        main_subject.required_by_relation.exclude(require_subject_id__in=ids_subject).delete()

        for subject in ref_data:
            subject_id = subject.get("subject_id")
            if not subject_id:
                continue
            if str(subject_id) == str(main_subject.id):
                raise ValidationError({
                    "err_msg": f"Môn học điều kiện không được trùng với môn học chính ({main_subject.name})."
                })
            type_req_obj = self._resolve_requirement_type(subject, subject_id)
            RequirementSubject.objects.update_or_create(
                subject=main_subject,
                require_subject_id=subject_id,
                type_requirement=type_req_obj,
            )

    @staticmethod
    def _validate_no_duplicates(ref_data) -> list:
        """Kiểm tra trùng lặp subject_id trong danh sách môn điều kiện."""
        ids_subject, seen_ids, duplicate_ids = [], set(), set()
        for item in ref_data:
            subj_id = item.get("subject_id")
            if not subj_id:
                continue
            ids_subject.append(subj_id)
            if subj_id in seen_ids:
                duplicate_ids.add(str(subj_id))
            seen_ids.add(subj_id)
        if duplicate_ids:
            raise ValidationError({
                "err_msg": f"Danh sách có chứa môn học bị trùng lặp: {', '.join(duplicate_ids)}."
            })
        return ids_subject

    @staticmethod
    def _resolve_requirement_type(subject: dict, subject_id):
        """Truy vấn và kiểm tra loại môn điều kiện hợp lệ."""
        req_type_data = subject.get("requirement_type")
        req_type_id = req_type_data.get("id") if isinstance(req_type_data, dict) else None
        type_req_obj = TypeRequirement.objects.filter(id=req_type_id).first() if req_type_id else None
        if not type_req_obj:
            raise ValidationError({"err_msg": f"Vui lòng chọn Loại môn điều kiện cho môn {subject_id}."})
        return type_req_obj


class ObjectiveOutcomesReferenceUpdater(ReferenceUpdater):
    """Đồng bộ danh sách mục tiêu môn học (CO) và liên kết PLO."""

    def update(self, instance, ref_data) -> None:
        if not instance:
            return
        incoming_ids = [item.get("id") for item in ref_data if item.get("id")]
        instance.course_objectives.exclude(id__in=incoming_ids).delete()

        for index, item in enumerate(ref_data, start=1):
            content = item.get("content")
            if not content:
                raise ValidationError({"err_msg": "Thiếu nội dung mục tiêu."})
            plos = item.get("programme_learning_outcomes")
            if not plos:
                raise ValidationError({"err_msg": "Không được bỏ trống PLO."})

            co_obj = self._upsert_objective(instance, item.get("id"), content, index)
            plo_ids = [
                int(p.get("id") if isinstance(p, dict) else p)
                for p in plos
                if (p.get("id") if isinstance(p, dict) else p)
            ]
            co_obj.programme_learning_outcomes.set(plo_ids)

    @staticmethod
    def _upsert_objective(syllabus, item_id, content: str, index: int):
        """Tạo mới hoặc cập nhật một mục tiêu môn học."""
        if not item_id:
            return syllabus.course_objectives.create(content=content, position=index)
        co_obj = syllabus.course_objectives.filter(id=item_id).first()
        if not co_obj:
            raise ValidationError({"err_msg": f"Không tìm thấy Mục tiêu (ID: {item_id})."})
        co_obj.content = content
        co_obj.position = index
        co_obj.save()
        return co_obj


class CourseLearningOutcomesReferenceUpdater(ReferenceUpdater):
    """Đồng bộ các CLO theo mục tiêu (CO) và mức độ liên kết PLO (rating 1–5)."""

    def update(self, instance, ref_data) -> None:
        for co_item in ref_data:
            if not co_item or not isinstance(co_item, dict) or not co_item.get("id"):
                continue
            co_id = co_item["id"]
            co = CourseObjective.objects.filter(id=co_id).first()
            if not co:
                raise ValidationError({"err_msg": f"Mục tiêu môn học (CO) mang ID {co_id} không tồn tại."})

            clos_data = co_item.get("clos", [])
            incoming_clo_ids = [
                c.get("id") for c in clos_data
                if isinstance(c, dict) and c.get("id") and str(c.get("id")).strip()
            ]
            CourseLearningOutcome.objects.filter(course_objective=co).exclude(id__in=incoming_clo_ids).delete()

            for index, clo_item in enumerate(clos_data, start=1):
                if not isinstance(clo_item, dict):
                    continue
                clo_obj = self._upsert_clo(co, clo_item, index)
                self._sync_clo_plo_links(clo_obj, clo_item.get("plos", []))

    @staticmethod
    def _upsert_clo(co, clo_item: dict, index: int):
        """Tạo mới hoặc cập nhật một Chuẩn đầu ra (CLO) thuộc CO."""
        content = clo_item.get("content")
        if not content:
            raise ValidationError({"err_msg": f"Vui lòng nhập nội dung cho CLO (thuộc CO{co.id})."})
        clo_id = clo_item.get("id")
        if not (clo_id and str(clo_id).strip()):
            return CourseLearningOutcome.objects.create(course_objective=co, content=content, position=index)
        clo_obj = CourseLearningOutcome.objects.filter(id=clo_id, course_objective=co).first()
        if not clo_obj:
            raise ValidationError({"err_msg": f"Không tìm thấy Chuẩn đầu ra (ID: {clo_id})."})
        clo_obj.content = content
        clo_obj.position = index
        clo_obj.save()
        return clo_obj

    @staticmethod
    def _sync_clo_plo_links(clo_obj, plos_data: list) -> None:
        """Đồng bộ mức độ liên kết CLO-PLO và xác thực rating trong khoảng 1..5."""
        incoming_plo_ids = [p.get("plo_id") for p in plos_data if isinstance(p, dict) and p.get("plo_id")]
        CloPloAssociation.objects.filter(clo=clo_obj).exclude(plo_id__in=incoming_plo_ids).delete()

        for plo_item in plos_data:
            plo_id = plo_item.get("plo_id")
            rating = plo_item.get("rating")
            if not plo_id or not rating:
                continue
            plo_obj = ProgrammeLearningOutcome.objects.filter(id=plo_id).first()
            if not plo_obj:
                raise ValidationError({"err_msg": f"Không tìm thấy PLO (ID: {plo_id})."})
            try:
                rating_num = int(rating)
            except (ValueError, TypeError):
                raise ValidationError({"err_msg": f"Mức độ liên kết PLO (rating) không hợp lệ ({rating})."})
            if rating_num < 1 or rating_num > 5:
                raise ValidationError({"err_msg": f"Mức độ liên kết PLO (rating) phải từ 1 đến 5 (giá trị: {rating})."})
            CloPloAssociation.objects.update_or_create(clo=clo_obj, plo=plo_obj, defaults={"rating": rating})


class LearningMaterialReferenceUpdater(ReferenceUpdater):
    """Kiểm tra trùng lặp và đồng bộ danh sách tài liệu học tập."""

    def update(self, instance, ref_data) -> None:
        self._validate_no_duplicates(ref_data)
        persisted_ids = []

        for item in ref_data:
            if not isinstance(item, dict):
                continue
            mat_obj, type_mat_obj = self._resolve_material_and_type(item)
            persisted_ids.append(mat_obj.id)
            SyllabusLearningMaterial.objects.update_or_create(
                syllabus=instance,
                learning_material=mat_obj,
                defaults={"type_material": type_mat_obj},
            )

        SyllabusLearningMaterial.objects.filter(syllabus=instance).exclude(
            learning_material_id__in=persisted_ids
        ).delete()

    @staticmethod
    def _validate_no_duplicates(ref_data) -> None:
        """Kiểm tra trùng lặp tài liệu theo ID hoặc tên không phân biệt hoa thường."""
        seen, duplicates = set(), set()
        for item in ref_data:
            if not isinstance(item, dict):
                continue
            mat_name = (item.get("name") or "").strip()
            if not mat_name:
                continue
            mat_id = item.get("id")
            identifier = str(mat_id).strip() if (mat_id and str(mat_id).strip()) else mat_name.lower()
            if identifier in seen:
                duplicates.add(mat_name)
            seen.add(identifier)
        if duplicates:
            raise ValidationError({"err_msg": f"Danh sách có chứa tài liệu bị trùng lặp: {', '.join(duplicates)}."})

    @staticmethod
    def _resolve_material_and_type(item: dict):
        """Xác thực tên tài liệu, phân loại tài liệu và trả về bộ đối tượng ORM."""
        mat_name = (item.get("name") or "").strip()
        if not mat_name:
            raise ValidationError({"err_msg": "Tên tài liệu không được để trống."})
        type_mat_data = item.get("type_material")
        if not type_mat_data or not isinstance(type_mat_data, dict) or not type_mat_data.get("id"):
            raise ValidationError({"err_msg": f"Vui lòng chọn Loại tài liệu cho '{mat_name}'."})
        type_mat_id = type_mat_data["id"]
        type_mat_obj = TypeLearningMaterial.objects.filter(id=type_mat_id).first()
        if not type_mat_obj:
            raise ValidationError({"err_msg": f"Không tìm thấy Phân loại tài liệu (ID: {type_mat_id})."})

        mat_id = item.get("id")
        if mat_id:
            mat_obj = LearningMaterial.objects.filter(id=mat_id).first()
            if not mat_obj:
                raise ValidationError({"err_msg": f"Không tìm thấy tài liệu ID: {mat_id}."})
        else:
            mat_obj, _ = LearningMaterial.objects.get_or_create(name=mat_name)
        return mat_obj, type_mat_obj


class AssessmentReferenceUpdater(ReferenceUpdater):
    """Kiểm tra tổng trọng số 100% và đồng bộ phương pháp đánh giá."""

    def update(self, instance, ref_data) -> None:
        self._validate_total_weight(ref_data)
        for item in ref_data:
            type_assessment_id = item.get("type_assessment", {}).get("id")
            if not type_assessment_id:
                continue
            assessment, _ = Assessment.objects.get_or_create(
                syllabus=instance, type_assessment_id=type_assessment_id
            )
            methods_data = item.get("assessment_methods", [])
            incoming_method_ids = [m.get("id") for m in methods_data if m.get("id")]
            assessment.assessment_methods.exclude(id__in=incoming_method_ids).delete()
            for method_data in methods_data:
                self._upsert_method(assessment, method_data)

    @staticmethod
    def _validate_total_weight(ref_data) -> None:
        """Kiểm tra trọng số từng bài 0..100% và tổng trọng số bằng đúng 100%."""
        total_weight = 0
        has_method = False
        for item in ref_data:
            for method in item.get("assessment_methods", []):
                has_method = True
                try:
                    w = int(method.get("weight", 0))
                except (ValueError, TypeError):
                    raise serializers.ValidationError({
                        "err_msg": f"Trọng số phương pháp đánh giá '{method.get('name', '')}' không hợp lệ."
                    })
                if w < 0 or w > 100:
                    raise serializers.ValidationError({
                        "err_msg": f"Trọng số của từng phương pháp đánh giá phải từ 0% đến 100% (ghi nhận: {w}%)."
                    })
                total_weight += w
        if has_method and total_weight != 100:
            raise serializers.ValidationError({
                "err_msg": f"Tổng trọng số đánh giá phải đúng 100%. Hiện tại hệ thống ghi nhận {total_weight}%."
            })

    @staticmethod
    def _upsert_method(assessment, method_data: dict) -> None:
        """Tạo mới hoặc cập nhật một bài đánh giá và liên kết CLO."""
        method_id = method_data.get("id")
        clo_ids = [c["id"] if isinstance(c, dict) else c for c in method_data.get("course_learning_outcomes", [])]
        if method_id:
            method = Method.objects.get(id=method_id, assessment=assessment)
            method.name = method_data.get("name", method.name)
            method.time = method_data.get("time", method.time)
            method.weight = method_data.get("weight", method.weight)
            method.save()
        else:
            method = Method.objects.create(
                assessment=assessment,
                name=method_data.get("name", ""),
                time=method_data.get("time", ""),
                weight=method_data.get("weight", 0),
            )
        method.course_learning_outcomes.set(clo_ids)


class TeachingScheduleReferenceUpdater(ReferenceUpdater):
    """Xác thực và đồng bộ toàn bộ kế hoạch giảng dạy của đề cương."""

    def update(self, instance, ref_data) -> None:
        self.validate_schedule_groups(ref_data)
        incoming_session_ids = []
        for group_data in (ref_data or []):
            schedule_group_id = (group_data.get("schedule_group") or {}).get("id")
            if not schedule_group_id:
                continue
            for session_item in group_data.get("teaching_sessions", []):
                saved_id = self.upsert_single_session(instance, schedule_group_id, session_item)
                incoming_session_ids.append(saved_id)
        TeachingSession.objects.filter(syllabus=instance).exclude(id__in=incoming_session_ids).delete()

    @staticmethod
    def find_duplicate_sessions_in_group(sessions) -> list[str]:
        """Tìm danh sách số buổi học bị trùng lặp trong một nhóm."""
        seen, duplicates = set(), set()
        for session_item in (sessions or []):
            raw_no = session_item.get("session_no")
            if raw_no is None or not str(raw_no).strip():
                continue
            try:
                s_no_int = int(raw_no)
            except (ValueError, TypeError):
                continue
            if s_no_int in seen:
                duplicates.add(str(s_no_int))
                continue
            seen.add(s_no_int)
        return sorted(duplicates, key=int)

    @classmethod
    def validate_schedule_groups(cls, ref_data) -> None:
        """Kiểm tra không có số buổi trùng lặp trong từng nhóm lịch dạy."""
        for idx, group_data in enumerate(ref_data or []):
            duplicates = cls.find_duplicate_sessions_in_group(group_data.get("teaching_sessions", []))
            if not duplicates:
                continue
            group_name = (group_data.get("schedule_group") or {}).get("name") or f"Nhóm {idx + 1}"
            raise serializers.ValidationError({
                "err_msg": f"Kế hoạch giảng dạy ({group_name}) có số buổi bị trùng lặp: Buổi {', '.join(duplicates)}."
            })

    @staticmethod
    def validate_session_content_not_blank(session_id, content, session_no) -> None:
        """Kiểm tra nội dung giảng dạy của buổi học không bị để trống."""
        is_new_blank = not session_id and (not content or not str(content).strip())
        is_existing_blank = bool(session_id and content is not None and not str(content).strip())
        if is_new_blank or is_existing_blank:
            raise serializers.ValidationError({
                "err_msg": f"Nội dung giảng dạy của Buổi {session_no} không được để trống."
            })

    @classmethod
    def upsert_single_session(cls, instance, schedule_group_id, session_item: dict):
        """Tạo mới hoặc cập nhật một buổi học cùng các liên kết đi kèm."""
        session_id = session_item.get("id")
        content = session_item.get("content")
        session_no = session_item.get("session_no", 1)
        cls.validate_session_content_not_blank(session_id, content, session_no)

        clo_ids = [c["id"] if isinstance(c, dict) else c for c in session_item.get("course_learning_outcomes", [])]
        assessment_ids = [a["id"] if isinstance(a, dict) else a for a in session_item.get("assessments", [])]
        material_ids = [m["id"] if isinstance(m, dict) else m for m in session_item.get("learning_materials", [])]

        session = TeachingSession.objects.filter(id=session_id, syllabus=instance).first() if session_id else None
        if session:
            session.schedule_group_id = schedule_group_id
            session.session_no = max(1, int(session_item.get("session_no", session.session_no) or 1))
            session.content = session_item.get("content", session.content)
            session.save()
        else:
            session = TeachingSession.objects.create(
                syllabus=instance,
                schedule_group_id=schedule_group_id,
                session_no=max(1, int(session_item.get("session_no", 1) or 1)),
                content=session_item.get("content", ""),
            )

        cls.save_session_activities(session, session_item)
        session.course_learning_outcomes.set(clo_ids)
        session.assessments.set(assessment_ids)
        session.learning_materials.set(material_ids)
        return session.id

    @staticmethod
    def save_session_activities(session, session_item: dict) -> None:
        """Thay thế danh sách hoạt động dạy học cho một buổi học."""
        incoming_activities = session_item.get("session_activities")
        if not isinstance(incoming_activities, list):
            return
        session.activities.all().delete()
        to_create = []
        for idx, act_item in enumerate(incoming_activities):
            if not isinstance(act_item, dict):
                continue
            nested_type = act_item.get("activity_type")
            nested_name = nested_type.get("name") if isinstance(nested_type, dict) else ""
            name = str(act_item.get("name") or nested_name or "").strip()
            if not name:
                continue
            raw_content = act_item.get("content")
            if raw_content is None:
                raw_content = act_item.get("activity", "")
            try:
                hours = max(0.0, float(act_item.get("hours") or 0))
            except (ValueError, TypeError):
                hours = 0.0
            to_create.append(
                TeachingSessionActivity(
                    teaching_session=session,
                    name=name[:150],
                    content=str(raw_content),
                    hours=hours,
                    position=idx,
                )
            )
        if to_create:
            TeachingSessionActivity.objects.bulk_create(to_create)


REFERENCE_UPDATERS: dict[str, ReferenceUpdater] = {
    "credit": CreditReferenceUpdater(),
    "requirement_subject": RequirementSubjectReferenceUpdater(),
    "objective_outcomes": ObjectiveOutcomesReferenceUpdater(),
    "objectives_and_outcomes": ObjectiveOutcomesReferenceUpdater(),
    "course_learning_outcomes": CourseLearningOutcomesReferenceUpdater(),
    "learning_material": LearningMaterialReferenceUpdater(),
    "assessment_method": AssessmentReferenceUpdater(),
    "teaching_sessions": TeachingScheduleReferenceUpdater(),
    "teaching_schedule": TeachingScheduleReferenceUpdater(),
}
