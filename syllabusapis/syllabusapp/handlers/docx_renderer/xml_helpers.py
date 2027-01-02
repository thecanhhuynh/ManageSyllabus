import copy
import re
from lxml import etree

from handlers.docx_utils import W_NS, wtag


def _apply_paragraph_style(p: etree._Element, effective: dict) -> None:
    pPr = p.find(wtag("pPr"))
    if pPr is None:
        pPr = etree.Element(wtag("pPr"))
        p.insert(0, pPr)

    if "alignment" in effective and effective["alignment"]:
        align_str = str(effective["alignment"]).strip().lower()
        val = "both" if align_str in ("justify", "both") else align_str
        jc = pPr.find(wtag("jc"))
        if jc is None:
            jc = etree.SubElement(pPr, wtag("jc"))
        jc.set(wtag("val"), val)

    _apply_paragraph_keep_next(pPr, effective.get("keep_with_next"))
    _apply_paragraph_indent(pPr, effective.get("indent_left"))
    _apply_paragraph_spacing(pPr, effective)


def _apply_paragraph_keep_next(pPr: etree._Element, keep_with_next) -> None:
    if keep_with_next is None:
        return
    existing = pPr.find(wtag("keepNext"))
    if keep_with_next:
        if existing is None:
            etree.SubElement(pPr, wtag("keepNext"))
        return
    if existing is not None:
        pPr.remove(existing)


def _resolve_indent_pt(indent_left) -> float:
    if indent_left is None:
        return 0.0
    try:
        indent_pt = float(indent_left)
    except (TypeError, ValueError):
        return 0.0
    return indent_pt if indent_pt > 0 else 0.0


def _apply_paragraph_indent(pPr: etree._Element, indent_left) -> None:
    indent_pt = _resolve_indent_pt(indent_left)
    if indent_pt <= 0:
        return
    ind = pPr.find(wtag("ind"))
    if ind is None:
        ind = etree.SubElement(pPr, wtag("ind"))
    existing_raw = ind.get(wtag("left"))
    existing_dxa = int(existing_raw) if existing_raw and existing_raw.isdigit() else 0
    ind.set(wtag("left"), str(existing_dxa + int(round(indent_pt * 20))))


def _apply_table_indent(table, indent_left) -> int:
    indent_pt = _resolve_indent_pt(indent_left)
    if indent_pt <= 0:
        return 0
    tbl = getattr(table, "_tbl", None)
    if tbl is None:
        return 0
    tbl_pr = tbl.tblPr
    if tbl_pr is None:
        tbl_pr = etree.Element(wtag("tblPr"))
        tbl.insert(0, tbl_pr)
    jc = tbl_pr.find(wtag("jc"))
    if jc is not None and jc.get(wtag("val"), "").lower() in {"center", "right"}:
        jc.set(wtag("val"), "left")
    indent_dxa = int(round(indent_pt * 20))
    tbl_ind = tbl_pr.find(wtag("tblInd"))
    if tbl_ind is None:
        tbl_ind = etree.SubElement(tbl_pr, wtag("tblInd"))
    tbl_ind.set(wtag("w"), str(indent_dxa))
    tbl_ind.set(wtag("type"), "dxa")
    return indent_dxa


def _apply_paragraph_spacing(pPr: etree._Element, effective: dict) -> None:
    spacing_keys = ("line_spacing", "space_before_pt", "space_after_pt")
    if not any(k in effective and effective[k] is not None for k in spacing_keys):
        return

    spacing = pPr.find(wtag("spacing"))
    if spacing is None:
        spacing = etree.SubElement(pPr, wtag("spacing"))

    if effective.get("line_spacing") is not None:
        spacing.set(wtag("line"), str(int(float(effective["line_spacing"]) * 240)))
        spacing.set(wtag("lineRule"), "auto")

    if effective.get("space_before_pt") is not None:
        spacing.set(wtag("before"), str(int(float(effective["space_before_pt"]) * 20)))

    if effective.get("space_after_pt") is not None:
        spacing.set(wtag("after"), str(int(float(effective["space_after_pt"]) * 20)))


def _toggle_tr_pr_flag(row, tag: str, enabled: bool | None) -> None:
    if enabled is None:
        return
    tr = getattr(row, "_tr", None)
    if tr is None:
        return
    tr_pr = tr.find(wtag("trPr"))
    if tr_pr is None:
        if not enabled:
            return
        tr_pr = etree.Element(wtag("trPr"))
        tr.insert(0, tr_pr)
    existing = tr_pr.find(wtag(tag))
    if enabled:
        if existing is None:
            etree.SubElement(tr_pr, wtag(tag))
        return
    if existing is not None:
        tr_pr.remove(existing)


def _apply_table_pagination(
    table,
    header_row_count: int = 1,
    prevent_row_split: bool = True,
    repeat_table_header: bool = True,
) -> None:
    rows = getattr(table, "rows", None)
    if not rows:
        return
    for idx, row in enumerate(rows):
        _toggle_tr_pr_flag(row, "cantSplit", prevent_row_split)
        if idx < header_row_count:
            _toggle_tr_pr_flag(row, "tblHeader", repeat_table_header)


def _apply_run_style(r: etree._Element, effective: dict) -> None:
    rPr = r.find(wtag("rPr"))
    if rPr is None:
        rPr = etree.Element(wtag("rPr"))
        r.insert(0, rPr)

    if effective.get("font_name"):
        font = str(effective["font_name"])
        rFonts = rPr.find(wtag("rFonts"))
        if rFonts is None:
            rFonts = etree.SubElement(rPr, wtag("rFonts"))
        for theme_attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            rFonts.attrib.pop(wtag(theme_attr), None)
        rFonts.set(wtag("ascii"), font)
        rFonts.set(wtag("hAnsi"), font)
        rFonts.set(wtag("eastAsia"), font)
        rFonts.set(wtag("cs"), font)

    if effective.get("font_size_pt") is not None:
        sz_val = str(int(float(effective["font_size_pt"]) * 2))
        for tag in ("sz", "szCs"):
            el = rPr.find(wtag(tag))
            if el is None:
                el = etree.SubElement(rPr, wtag(tag))
            el.set(wtag("val"), sz_val)

    _toggle_xml_element(rPr, "b", effective.get("bold"))
    _toggle_xml_element(rPr, "i", effective.get("italic"))
    _toggle_underline(rPr, effective.get("underline"))
    _apply_color(rPr, effective.get("color"))


def _apply_color(rPr: etree._Element, color_val) -> None:
    existing = rPr.find(wtag("color"))
    if not color_val:
        if existing is not None:
            rPr.remove(existing)
        return

    hex_val = str(color_val).lstrip("#").upper()
    if hex_val == "AUTO":
        if existing is not None:
            rPr.remove(existing)
        return

    if existing is None:
        existing = etree.SubElement(rPr, wtag("color"))
    existing.set(wtag("val"), hex_val)


def _toggle_xml_element(rPr: etree._Element, tag: str, value: bool | None) -> None:
    if value is None:
        return
    existing = rPr.find(wtag(tag))
    if existing is None:
        existing = etree.SubElement(rPr, wtag(tag))
    existing.set(wtag("val"), "1" if value else "0")


def _toggle_underline(rPr: etree._Element, value: bool | None) -> None:
    if value is None:
        return
    existing = rPr.find(wtag("u"))
    if value:
        if existing is None:
            existing = etree.SubElement(rPr, wtag("u"))
        existing.set(wtag("val"), "single")
        return
    if existing is not None:
        rPr.remove(existing)


def _append_xml_to_body(doc, xml_snippet: str) -> None:
    body = doc._body._element
    sect_pr = body.find(wtag("sectPr"))
    wrapped = f'<root xmlns:w="{W_NS}">{xml_snippet}</root>'

    try:
        root = etree.fromstring(wrapped.encode("utf-8"))
        for elem in list(root):
            if sect_pr is not None:
                sect_pr.addprevious(elem)
            else:
                body.append(elem)
    except etree.XMLSyntaxError:
        p = doc.add_paragraph(xml_snippet)
        if sect_pr is not None:
            sect_pr.addprevious(p._p)


def _override_xml_title_label(xml_string: str, new_name: str) -> str:
    clean_name = (new_name or "").strip().rstrip(":").strip()
    if not xml_string or not clean_name:
        return xml_string

    try:
        wrapped = f'<root xmlns:w="{W_NS}">{xml_string}</root>'
        root = etree.fromstring(wrapped.encode("utf-8"))
        for p in root.findall(f".//{wtag('p')}"):
            runs = p.findall(wtag("r"))
            if not runs:
                continue
            t_els = runs[0].findall(wtag("t"))
            if not t_els:
                continue
            raw_text = t_els[0].text or ""
            placeholder_idx = raw_text.find("{{")
            if placeholder_idx > 0:
                t_els[0].text = f"{clean_name}: {raw_text[placeholder_idx:]}"
            elif placeholder_idx == -1:
                t_els[0].text = f"{clean_name}: "
            t_els[0].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            break
        return "".join(
            etree.tostring(child, encoding="utf-8").decode("utf-8")
            for child in root
        )
    except Exception:
        return xml_string


NUMBERING_TAB_POS_DXA = 540


def _apply_number_tab_stop(p_el: etree._Element, tab_pos_dxa: int = NUMBERING_TAB_POS_DXA) -> None:
    p_pr = p_el.find(wtag("pPr"))
    if p_pr is None:
        p_pr = etree.Element(wtag("pPr"))
        p_el.insert(0, p_pr)
    tabs = p_pr.find(wtag("tabs"))
    if tabs is None:
        tabs = etree.SubElement(p_pr, wtag("tabs"))
    tab = etree.SubElement(tabs, wtag("tab"))
    tab.set(wtag("val"), "left")
    tab.set(wtag("pos"), str(tab_pos_dxa))


def _insert_tab_after_prefix(run_el: etree._Element, prefix: str, rest: str) -> None:
    t_els = run_el.findall(wtag("t"))
    if not t_els:
        return
    t_els[0].text = prefix
    for extra in t_els[1:]:
        run_el.remove(extra)
    etree.SubElement(run_el, wtag("tab"))
    rest_t = etree.SubElement(run_el, wtag("t"))
    rest_t.text = rest
    rest_t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")


def _prepend_position_to_xml(xml_string: str, position: int | None) -> str:
    if not position or not xml_string:
        return xml_string

    try:
        wrapped = f'<root xmlns:w="{W_NS}">{xml_string}</root>'
        root = etree.fromstring(wrapped.encode("utf-8"))
        for p in root.findall(f".//{wtag('p')}"):
            runs = p.findall(wtag("r"))
            if not runs:
                continue
            first_run = runs[0]
            t_els = first_run.findall(wtag("t"))
            if not t_els:
                continue
            t_text = t_els[0].text or ""
            existing = re.match(r"^(\d+[\.\)\-])\s+(.*)$", t_text)
            if existing:
                _apply_number_tab_stop(p)
                _insert_tab_after_prefix(first_run, existing.group(1), existing.group(2))
                break
            _apply_number_tab_stop(p)
            _insert_tab_after_prefix(first_run, f"{position}.", t_text)
            break
        return "".join(
            etree.tostring(child, encoding="utf-8").decode("utf-8")
            for child in root
        )
    except Exception:
        return xml_string


def _split_placeholder_run(p: etree._Element, run: etree._Element, text: str) -> etree._Element | None:
    idx = text.find("{{")
    if idx <= 0:
        return None
    title_text = text[:idx]
    content_text = text[idx:]

    t_els = run.findall(wtag("t"))
    if not t_els:
        return None
    t_els[0].text = title_text
    for extra_t in t_els[1:]:
        run.remove(extra_t)

    new_run = copy.deepcopy(run)
    new_t = new_run.find(wtag("t"))
    if new_t is not None:
        new_t.text = content_text

    run_idx = list(p).index(run)
    p.insert(run_idx + 1, new_run)
    return new_run


def _split_runs_by_role(p: etree._Element) -> tuple[list, list]:
    title_runs = []
    content_runs = []
    for run in list(p.findall(wtag("r"))):
        text = "".join(t.text or "" for t in run.findall(wtag("t")))
        if "{{" in text and "}}" in text:
            new_run = _split_placeholder_run(p, run, text)
            if new_run is not None:
                title_runs.append(run)
                content_runs.append(new_run)
                continue
            content_runs.append(run)
            continue
        title_runs.append(run)
    return title_runs, content_runs


def _format_xml_paragraph(
    p: etree._Element,
    t_style: dict,
    c_style: dict,
    fb_style: dict,
    t_fb_style: dict | None = None,
) -> None:
    title_runs, content_runs = _split_runs_by_role(p)
    if not content_runs and not t_style:
        content_runs = title_runs
        title_runs = []

    clean_t = {k: v for k, v in (t_style or {}).items() if v is not None}
    clean_c = {k: v for k, v in (c_style or {}).items() if v is not None}
    effective_para = (
        {**fb_style, **clean_c, **clean_t}
        if (title_runs and not content_runs)
        else {**fb_style, **clean_t, **clean_c}
    )
    _apply_paragraph_style(p, effective_para)

    actual_title_fb = t_fb_style if t_fb_style is not None else fb_style
    effective_title = {**actual_title_fb, **t_style}
    effective_content = {**fb_style, **c_style}

    for r in title_runs:
        _apply_run_style(r, effective_title)
    for r in content_runs:
        _apply_run_style(r, effective_content)


def _normalize_apply_styles(
    title_style: dict | None,
    content_style: dict | None,
    fallback_style: dict | None,
) -> tuple[dict, dict, dict]:
    if fallback_style is not None:
        return dict(title_style or {}), dict(content_style or {}), dict(fallback_style)
    if content_style is not None:
        return dict(title_style or {}), dict(title_style or {}), dict(content_style)
    return dict(title_style or {}), dict(title_style or {}), {}


def _apply_style_to_xml(
    xml_snippet: str,
    title_style: dict | None = None,
    content_style: dict | None = None,
    fallback_style: dict | None = None,
    title_fallback: dict | None = None,
) -> str:
    if not xml_snippet or not xml_snippet.strip():
        return xml_snippet

    t_style, c_style, fb_style = _normalize_apply_styles(
        title_style, content_style, fallback_style
    )
    if not t_style and not c_style and not fb_style and not title_fallback:
        return xml_snippet

    try:
        wrapped = f'<root xmlns:w="{W_NS}">{xml_snippet}</root>'
        root = etree.fromstring(wrapped.encode("utf-8"))

        for p in root.findall(f".//{wtag('p')}"):
            _format_xml_paragraph(p, t_style, c_style, fb_style, title_fallback)

        return "".join(
            etree.tostring(child, encoding="utf-8").decode("utf-8")
            for child in root
        )
    except Exception:
        return xml_snippet


def _extract_styles(style_config: dict | None) -> tuple[dict, dict]:
    cfg = style_config or {}
    has_new_schema = "title_style" in cfg or "content_style" in cfg
    if has_new_schema:
        return (
            dict(cfg.get("title_style") or {}),
            dict(cfg.get("content_style") or {}),
        )
    return ({}, dict(cfg))
