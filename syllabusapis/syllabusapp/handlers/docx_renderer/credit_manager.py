from docx import Document

from handlers.docx_utils import resolve_bullet_prefix
from syllabuses.models import Syllabus, TemplateBlock

from .blocks.base_post_render_strategy import BasePostRenderStrategy


class CreditRenderStrategy(BasePostRenderStrategy):

    @staticmethod
    def _extract_credit_data(sub_section: dict, label_overrides: dict | None = None) -> dict:
        ref_data = sub_section.get("reference_data") or {}
        th = int(ref_data.get("number_theory") or 0)
        pr = int(ref_data.get("number_practice") or 0)
        st = int(ref_data.get("hour_self_study") or 0)
        cr_labels = (label_overrides or {}).get("credit", {})
        return {
            "total": th + pr,
            "theory": th,
            "practice": pr,
            "self_study": st,
            "lbl_total": cr_labels.get("credit_total") or "Tổng số",
            "lbl_theory": cr_labels.get("number_theory") or "Lý thuyết",
            "lbl_practice": cr_labels.get("number_practice") or "Thực hành",
            "lbl_self_study": cr_labels.get("hour_self_study") or "Số giờ tự học",
            "id": ref_data.get("id"),
        }


class CreditTableStrategy(CreditRenderStrategy):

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
        return new_paras, new_tables


class CreditInlineTextStrategy(CreditRenderStrategy):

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
        list_indent_pt: float = 0,
    ) -> tuple[list, list]:
        self._clear_previous_elements(new_paras, new_tables)
        data = self._extract_credit_data(sub_section, label_overrides)
        custom_items = self._extract_custom_items(
            custom_columns, syllabus, data["id"], skip_empty=True
        )
        custom_text = (
            ", " + ", ".join(f"{lbl}: {val}" for lbl, val in custom_items)
            if custom_items
            else ""
        )

        para = doc.add_paragraph()
        self._apply_list_indent(para._p, list_indent_pt)
        prefix = resolve_bullet_prefix(list_bullet, 1)
        if prefix:
            para.add_run(prefix)
        run_total = para.add_run(f"{data['lbl_total']}: ")
        run_total.bold = True
        para.add_run(f"{data['total']} tín chỉ ")
        para.add_run(
            f"({data['lbl_theory']}: {data['theory']}, "
            f"{data['lbl_practice']}: {data['practice']}, "
            f"{data['lbl_self_study']}: {data['self_study']} giờ{custom_text})"
        )
        return [para], []


class CreditBulletTextStrategy(CreditRenderStrategy):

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
        list_indent_pt: float = 0,
    ) -> tuple[list, list]:
        self._clear_previous_elements(new_paras, new_tables)
        data = self._extract_credit_data(sub_section, label_overrides)
        items = [
            (data["lbl_total"], f"{data['total']} tín chỉ"),
            (data["lbl_theory"], f"{data['theory']} tín chỉ"),
            (data["lbl_practice"], f"{data['practice']} tín chỉ"),
            (data["lbl_self_study"], f"{data['self_study']} giờ"),
        ]
        items.extend(
            self._extract_custom_items(custom_columns, syllabus, data["id"], skip_empty=True)
        )
        return (
            self._render_bullet_items(
                doc, items, list_bullet=list_bullet, list_indent_pt=list_indent_pt
            ),
            [],
        )


class CreditManager:

    _STRATEGIES: dict[str, CreditRenderStrategy] = {
        "TABLE": CreditTableStrategy(),
        "TEXT_INLINE": CreditInlineTextStrategy(),
        "TEXT_BULLET": CreditBulletTextStrategy(),
        "TEXT": CreditInlineTextStrategy(),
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
        disp_type = str(cfg.get("display_type", "TABLE")).upper()
        if disp_type == "TABLE":
            strategy = cls._STRATEGIES["TABLE"]
        else:
            fmt = str(cfg.get("text_format", "INLINE")).upper()
            strategy = cls._STRATEGIES.get(f"TEXT_{fmt}", cls._STRATEGIES["TEXT"])

        kwargs = {
            "custom_columns": custom_columns,
            "syllabus": syllabus,
            "label_overrides": label_overrides,
        }
        if not isinstance(strategy, CreditTableStrategy):
            kwargs["list_bullet"] = cfg.get("list_bullet", "bullet")
            kwargs["list_indent_pt"] = cfg.get("list_indent_pt") or 0
        return strategy.render(doc, sub_section, new_paras, new_tables, **kwargs)
