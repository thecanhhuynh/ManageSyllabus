"""Renderer khối Footer cuối tài liệu DOCX (dòng ngày ban hành + bảng chữ ký theo vai trò)."""
import os
import re
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Inches, Pt

from .style_helpers import apply_line_style


class FooterSignatureRenderer:
    """Render dòng địa danh ngày tháng (hỗ trợ macro) và bảng chữ ký nhiều cột."""

    def render(self, doc: Document, config: dict | None = None, syllabus=None) -> None:
        """Render dòng ngày ban hành và bảng chữ ký ở cuối nội dung tài liệu."""
        cfg = (
            config.get("footer")
            if isinstance(config, dict) and "footer" in config
            else (config or {})
        )
        self.render_date_line(doc, cfg, syllabus=syllabus)
        self.render_signature_table(doc, cfg, syllabus=syllabus)

    def render_date_line(self, doc: Document, config: dict, syllabus=None) -> None:
        """Render dòng địa danh và ngày tháng ban hành căn phải cuối tài liệu."""
        date_cfg = config.get("date_line") or config.get("date_location")
        raw_text, style = "", {}
        if isinstance(date_cfg, dict):
            raw_text = date_cfg.get("text") or ""
            style = date_cfg.get("style") or {}
        elif isinstance(date_cfg, str):
            raw_text = date_cfg

        date_text = self.format_date_text(raw_text, syllabus)
        p = doc.add_paragraph()
        p.add_run(date_text)
        default_style = {
            "font_name": "Times New Roman",
            "font_size_pt": 13,
            "italic": True,
            "alignment": "RIGHT",
            "space_before_pt": 24,
            "space_after_pt": 6,
        }
        apply_line_style(p, style, default_style)

    @staticmethod
    def format_date_text(raw_text: str, syllabus) -> str:
        """Thay thế các thẻ ngày tháng hoặc ngày phê duyệt vào chuỗi mẫu."""
        d = getattr(syllabus, "approved_date", None) if syllabus else None
        if not d and syllabus and getattr(syllabus, "created_date", None):
            d = syllabus.created_date
        if not d:
            return raw_text or "Thành phố Hồ Chí Minh, ngày ... tháng ... năm 202..."

        d_str, m_str, y_str = f"{d.day:02d}", f"{d.month:02d}", f"{d.year}"
        if not raw_text:
            return f"Thành phố Hồ Chí Minh, ngày {d_str} tháng {m_str} năm {y_str}"

        res = raw_text
        macro_map = {
            "{DD}": d_str, "{MM}": m_str, "{YYYY}": y_str,
            "{dd}": d_str, "{mm}": m_str, "{yyyy}": y_str,
            "{day}": d_str, "{month}": m_str, "{year}": y_str,
        }
        if any(k in res for k in macro_map):
            for k, v in macro_map.items():
                res = res.replace(k, v)
            return res

        res = re.sub(r"\bDD\b", d_str, res)
        res = re.sub(r"\bMM\b", m_str, res)
        res = re.sub(r"\bYYYY\b", y_str, res)
        if res != raw_text:
            return res

        if syllabus and syllabus.is_approved:
            pattern = r"(ngày\s+)\d{1,2}(\s+tháng\s+)\d{1,2}(\s+năm\s+)\d{4}"
            if re.search(pattern, raw_text):
                return re.sub(pattern, rf"\g<1>{d_str}\g<2>{m_str}\g<3>{y_str}", raw_text)
        return raw_text

    def render_signature_table(self, doc: Document, config: dict, syllabus=None) -> None:
        """Tạo bảng chữ ký nhiều cột và điền thông tin cho từng vai trò."""
        sig_cfg = config.get("signature_table", {})
        columns = sig_cfg.get("columns", []) if isinstance(sig_cfg, dict) else []
        col_count = max(2, len(columns))

        tbl = doc.add_table(rows=1, cols=col_count)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False

        col_width = Inches(6.5 / col_count)
        cells = tbl.rows[0].cells
        for i in range(col_count):
            cells[i].width = col_width
            col_data = columns[i] if i < len(columns) else {}
            cell_info = self.get_signature_cell_info(i, col_data, syllabus)
            self.populate_sig_cell(cells[i], col_data, **cell_info)

    @staticmethod
    def get_user_display_name(user) -> str:
        """Trả về họ tên đầy đủ hoặc username hiển thị của người dùng."""
        if not user:
            return ""
        last = (getattr(user, "last_name", "") or "").strip()
        first = (getattr(user, "first_name", "") or "").strip()
        return f"{last} {first}".strip() or (getattr(user, "username", "") or "").strip()

    def get_signature_cell_info(self, index: int, col_data: dict, syllabus) -> dict:
        """Xác định thông tin chức danh, tên và chữ ký theo vai trò của cột."""
        role_key = (col_data.get("role_key") or "").lower().strip()
        if role_key == "faculty_dean" or (not role_key and index == 0):
            return self._get_faculty_leader_sig_info(col_data, syllabus)
        if role_key == "lecturer" or (not role_key and index == 1):
            return self._get_lecturer_sig_info(col_data, syllabus)
        if role_key == "head_of_dept":
            return self._get_head_of_dept_sig_info(col_data, syllabus)
        if role_key == "custom":
            return self._get_custom_sig_info(col_data)
        return self._get_lecturer_sig_info(col_data, syllabus)

    def _get_faculty_leader_sig_info(self, col_data: dict, syllabus) -> dict:
        """Lấy thông tin chức danh, họ tên và chữ ký của lãnh đạo khoa."""
        fac_name = getattr(syllabus.faculty, "name", "Công nghệ Thông tin") if syllabus and syllabus.faculty else "Công nghệ Thông tin"
        clean_fac = fac_name[5:].strip() if fac_name.lower().startswith("khoa ") else fac_name.strip()

        leader = self._resolve_faculty_leader(syllabus)
        role = getattr(leader, "faculty_role", "dean")
        role_titles = {
            "dean": (f"TRƯỞNG KHOA {clean_fac.upper()}", "DEAN"),
            "vice_dean": (f"PHÓ TRƯỞNG KHOA {clean_fac.upper()}", "DEPUTY DEAN"),
            "head_of_dept": ("TRƯỞNG BỘ MÔN", "HEAD OF DEPARTMENT"),
        }
        def_t1, def_t2 = role_titles.get(role, (f"PHỤ TRÁCH KHOA {clean_fac.upper()}", "DEPUTY DEAN"))

        user = getattr(leader, "user", None) or getattr(syllabus, "approved_by", None)
        user_name = self.get_user_display_name(user)
        def_name = user_name if user_name else col_data.get("name") or "TS. Trương Hoàng Vinh"
        sig_img_path = self.get_sig_img_path(leader, check_approved=True, syllabus=syllabus, role="faculty_dean")
        return {
            "def_t1": def_t1,
            "def_t2": def_t2,
            "def_sub": col_data.get("subtitle") or "(Ký và ghi rõ họ tên-Signed with fullname)",
            "def_name": def_name,
            "sig_img_path": sig_img_path,
            "has_syllabus": bool(syllabus),
        }

    def _get_lecturer_sig_info(self, col_data: dict, syllabus) -> dict:
        """Lấy thông tin chức danh, họ tên và chữ ký của giảng viên biên soạn."""
        lecturer = getattr(syllabus, "lecturer", None) if syllabus else None
        user = getattr(lecturer, "user", None) if lecturer else None
        user_name = self.get_user_display_name(user)
        def_name = user_name if user_name else col_data.get("name") or "ThS. Dương Hữu Thành"
        sig_img_path = self.get_sig_img_path(lecturer, check_approved=False, syllabus=syllabus, role="lecturer")
        return {
            "def_t1": "GIẢNG VIÊN BIÊN SOẠN",
            "def_t2": "ACADEMIC",
            "def_sub": col_data.get("subtitle") or "(Ký và ghi rõ họ tên-Signed with fullname)",
            "def_name": def_name,
            "sig_img_path": sig_img_path,
            "has_syllabus": bool(syllabus),
        }

    def _get_head_of_dept_sig_info(self, col_data: dict, syllabus) -> dict:
        """Lấy thông tin chức danh, họ tên và chữ ký của trưởng bộ môn."""
        leader = self._resolve_head_of_dept(syllabus)
        user_name = self.get_user_display_name(getattr(leader, "user", None))
        def_name = user_name if user_name else col_data.get("name") or "Trưởng Bộ Môn"
        sig_img_path = self.get_sig_img_path(leader, check_approved=False, syllabus=syllabus, role="head_of_dept")
        return {
            "def_t1": "TRƯỞNG BỘ MÔN",
            "def_t2": "HEAD OF DEPARTMENT",
            "def_sub": col_data.get("subtitle") or "(Ký và ghi rõ họ tên-Signed with fullname)",
            "def_name": def_name,
            "sig_img_path": sig_img_path,
            "has_syllabus": bool(syllabus),
        }

    @staticmethod
    def _get_custom_sig_info(col_data: dict) -> dict:
        """Trích xuất thông tin chức danh và tên từ cột chữ ký tùy chỉnh."""
        t_lines = col_data.get("title_lines") or []
        t1 = t_lines[0].get("text") if len(t_lines) > 0 else "CHỨC DANH"
        t2 = t_lines[1].get("text") if len(t_lines) > 1 else ""
        return {
            "def_t1": t1,
            "def_t2": t2,
            "def_sub": col_data.get("subtitle") or "(Ký và ghi rõ họ tên)",
            "def_name": col_data.get("name") or "",
            "sig_img_path": None,
            "has_syllabus": False,
        }

    @staticmethod
    def _resolve_faculty_leader(syllabus):
        """Tìm hồ sơ lãnh đạo khoa phê duyệt hoặc trưởng/phó khoa của đề cương."""
        if not syllabus:
            return None
        if syllabus.approved_by and hasattr(syllabus.approved_by, "lecturer_profile"):
            return syllabus.approved_by.lecturer_profile
        if not syllabus.faculty:
            return None
        from syllabuses.models import Lecturer
        return Lecturer.objects.filter(
            faculty=syllabus.faculty, faculty_role__in=["dean", "vice_dean"]
        ).first()

    @staticmethod
    def _resolve_head_of_dept(syllabus):
        """Tìm hồ sơ trưởng bộ môn thuộc khoa của đề cương."""
        if not syllabus or not syllabus.faculty:
            return None
        from syllabuses.models import Lecturer
        return Lecturer.objects.filter(faculty=syllabus.faculty, faculty_role="head_of_dept").first()

    @staticmethod
    def get_sig_img_path(lecturer, check_approved: bool, syllabus=None, role: str = None) -> str | None:
        """Tìm đường dẫn ảnh chữ ký từ snapshot đã ký hoặc hồ sơ giảng viên."""
        if check_approved and syllabus and not syllabus.is_approved:
            return None
        if syllabus and role:
            from syllabuses.models import SyllabusSignature
            sig = SyllabusSignature.objects.filter(
                syllabus=syllabus, role=role, status=SyllabusSignature.SignatureStatus.SIGNED
            ).first()
            if sig and sig.signature_image:
                try:
                    p = sig.signature_image.path
                    if os.path.exists(p):
                        return p
                except Exception:
                    pass
        if not lecturer or not getattr(lecturer, "signature_image", None):
            return None
        try:
            p = lecturer.signature_image.path
            return p if os.path.exists(p) else None
        except Exception:
            return None

    def populate_sig_cell(
        self,
        cell,
        col_data: dict,
        def_t1: str,
        def_t2: str,
        def_sub: str,
        def_name: str,
        sig_img_path: str | None = None,
        has_syllabus: bool = False,
    ) -> None:
        """Điền viền nét đứt, chức danh, ghi chú, ảnh chữ ký và tên vào ô."""
        dashed_border = (
            f'<w:tcBorders {nsdecls("w")}>'
            f'<w:top w:val="dashed" w:sz="4" w:space="0" w:color="AAAAAA"/>'
            f'<w:left w:val="dashed" w:sz="4" w:space="0" w:color="AAAAAA"/>'
            f'<w:bottom w:val="dashed" w:sz="4" w:space="0" w:color="AAAAAA"/>'
            f'<w:right w:val="dashed" w:sz="4" w:space="0" w:color="AAAAAA"/>'
            f"</w:tcBorders>"
        )
        cell._tc.get_or_add_tcPr().append(parse_xml(dashed_border))

        (t1, s1), (t2, s2) = self.extract_titles_with_styles(col_data, def_t1, def_t2, override_text=has_syllabus)
        subtitle = col_data.get("subtitle") or def_sub
        sub_style = col_data.get("subtitle_style") or {}
        name = def_name if has_syllabus else (col_data.get("name") or def_name)
        name_style = col_data.get("name_style") or {}

        p1 = cell.paragraphs[0]
        p1.add_run(f"{t1}\n{t2}" if not s2 else t1)
        apply_line_style(p1, s1, {"alignment": "CENTER", "bold": True, "font_size_pt": 12})

        if s2 and t2:
            p2 = cell.add_paragraph()
            p2.add_run(t2)
            apply_line_style(p2, s2, {"alignment": "CENTER", "bold": True, "font_size_pt": 11})

        p_sub = cell.add_paragraph()
        p_sub.add_run(subtitle)
        apply_line_style(p_sub, sub_style, {"alignment": "CENTER", "italic": True, "font_size_pt": 11})

        if sig_img_path:
            p_img = cell.add_paragraph()
            p_img.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img.paragraph_format.space_before = Pt(4)
            p_img.paragraph_format.space_after = Pt(4)
            p_img.add_run().add_picture(sig_img_path, height=Pt(40))
        else:
            for _ in range(4):
                cell.add_paragraph()

        p_name = cell.add_paragraph()
        p_name.add_run(name)
        apply_line_style(p_name, name_style, {"alignment": "CENTER", "bold": True, "font_size_pt": 12})

    @staticmethod
    def extract_titles_with_styles(
        col_data: dict, def1: str, def2: str, override_text: bool = False
    ) -> tuple[tuple[str, dict], tuple[str, dict]]:
        """Tách hai dòng chức danh kèm style từ cấu hình cột chữ ký."""
        title_lines = col_data.get("title_lines", [])
        t1, s1 = def1, {}
        t2, s2 = def2, {}
        if len(title_lines) > 0:
            item = title_lines[0]
            cfg_text = item.get("text", def1) if isinstance(item, dict) else str(item)
            t1 = def1 if (override_text and def1) else cfg_text
            s1 = item.get("style", {}) if isinstance(item, dict) else {}
        if len(title_lines) > 1:
            item = title_lines[1]
            cfg_text = item.get("text", def2) if isinstance(item, dict) else str(item)
            t2 = def2 if (override_text and def2) else cfg_text
            s2 = item.get("style", {}) if isinstance(item, dict) else {}
        return (t1, s1), (t2, s2)
