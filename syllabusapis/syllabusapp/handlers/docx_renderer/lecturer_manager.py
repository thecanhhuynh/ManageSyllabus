from docx import Document
from docx.shared import Inches

from handlers.docx_utils import LIST_BULLET_PREFIXES, resolve_bullet_prefix
from syllabuses.models import Syllabus, TemplateBlock

from .blocks.base_post_render_strategy import BasePostRenderStrategy

__all__ = [
    "LIST_BULLET_PREFIXES",
    "resolve_bullet_prefix",
    "LecturerRenderStrategy",
    "LecturerTableStrategy",
    "LecturerTextStrategy",
    "LecturerManager",
]


class LecturerRenderStrategy(BasePostRenderStrategy):

    @staticmethod
    def _extract_lecturer_items(
        sub_section: dict, label_overrides: dict | None = None
    ) -> list[tuple[str, str]]:
        ref_data = sub_section.get("reference_data") or {}
        first = (ref_data.get("first_name") or "").strip()
        last = (ref_data.get("last_name") or "").strip()
        lecturer = f"{last} {first}".strip() or first or "-"
        lec_labels = (label_overrides or {}).get("lecturer_info", {})
        return [
            (lec_labels.get("faculty") or "Khoa/Bộ môn", (ref_data.get("faculty") or "").strip() or "-"),
            (lec_labels.get("lecturer") or "Giảng viên", lecturer),
            (lec_labels.get("email") or "Email", (ref_data.get("email") or "").strip() or "-"),
            (lec_labels.get("room") or "Phòng", (ref_data.get("room") or "").strip() or "-"),
        ]


class LecturerTableStrategy(LecturerRenderStrategy):

    def render(
        self,
        doc: Document,
        sub_section: dict,
        new_paras: list,
        new_tables: list,
        custom_columns: list[dict] | None = None,
        syllabus: Syllabus | None = None,
        label_overrides: dict | None = None,
    ) -> tuple[list, list]:
        if new_tables:
            return new_paras, new_tables

        for para in new_paras:
            para._element.getparent().remove(para._element)

        table = doc.add_table(rows=0, cols=2)
        table.style = "Table Grid"
        table.autofit = False

        col_widths = (Inches(2.275), Inches(4.225))
        for label, val in self._extract_lecturer_items(sub_section, label_overrides):
            row = table.add_row()
            row.cells[0].text = label
            row.cells[1].text = val
            row.cells[0].width = col_widths[0]
            row.cells[1].width = col_widths[1]

        for idx, width in enumerate(col_widths):
            table.columns[idx].width = width
        return [], [table]


class LecturerTextStrategy(LecturerRenderStrategy):

    def render(
        self,
        doc: Document,
        sub_section: dict,
        new_paras: list,
        new_tables: list,
        custom_columns: list[dict] | None = None,
        syllabus: Syllabus | None = None,
        label_overrides: dict | None = None,
        list_bullet: str = "bullet",
        label_bold: bool = True,
        list_indent_pt: float = 0,
    ) -> tuple[list, list]:
        self._clear_previous_elements(new_paras, new_tables)
        items = self._extract_lecturer_items(sub_section, label_overrides)
        ref_data = sub_section.get("reference_data") or {}
        items.extend(
            self._extract_custom_items(custom_columns, syllabus, ref_data.get("id"))
        )
        return (
            self._render_bullet_items(
                doc,
                items,
                list_bullet=list_bullet,
                label_bold=label_bold,
                list_indent_pt=list_indent_pt,
            ),
            [],
        )


class LecturerManager:

    _STRATEGIES: dict[str, LecturerRenderStrategy] = {
        "TABLE": LecturerTableStrategy(),
        "TEXT": LecturerTextStrategy(),
    }

    @classmethod
    def render(
        cls,
        doc: Document,
        block: TemplateBlock,
        sub_section: dict,
        new_paras: list,
        new_tables: list,
        custom_columns: list[dict] | None = None,
        syllabus: Syllabus | None = None,
        label_overrides: dict | None = None,
    ) -> tuple[list, list]:
        cfg = block.config or {}
        disp_type = cfg.get("display_type")
        if disp_type is None and new_paras and not new_tables:
            return new_paras, new_tables
        strategy = cls._STRATEGIES.get(str(disp_type or "TABLE").upper(), cls._STRATEGIES["TABLE"])
        kwargs = {
            "custom_columns": custom_columns,
            "syllabus": syllabus,
            "label_overrides": label_overrides,
        }
        if isinstance(strategy, LecturerTextStrategy):
            kwargs["list_bullet"] = cfg.get("list_bullet", "bullet")
            kwargs["list_indent_pt"] = cfg.get("list_indent_pt") or 0
            if isinstance(cfg.get("label_bold"), bool):
                kwargs["label_bold"] = cfg["label_bold"]
        return strategy.render(doc, sub_section, new_paras, new_tables, **kwargs)
