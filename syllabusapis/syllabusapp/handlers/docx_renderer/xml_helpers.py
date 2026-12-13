"""XML helper functions cho DOCX rendering."""
import copy
import re
from lxml import etree

from handlers.docx_utils import W_NS, wtag


def _apply_paragraph_style(p: etree._Element, effective: dict) -> None:
    """Áp dụng căn lề và giãn dòng vào phần tử w:pPr của đoạn văn."""
    # Chuẩn OOXML bắt buộc <w:pPr> phải là thẻ con đầu tiên của <w:p> (index 0).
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

    if not any(k in effective and effective[k] is not None for k in ("line_spacing", "space_before_pt", "space_after_pt")):
        return

    spacing = pPr.find(wtag("spacing"))
    if spacing is None:
        spacing = etree.SubElement(pPr, wtag("spacing"))

    # Đơn vị giãn dòng Word: 240 = 1.0 dòng (vd: 1.15 -> 276, 1.5 -> 360).
    if effective.get("line_spacing") is not None:
        spacing.set(wtag("line"), str(int(float(effective["line_spacing"]) * 240)))
        spacing.set(wtag("lineRule"), "auto")

    # Đơn vị khoảng cách đoạn là twips: 1 pt = 20 twips.
    if effective.get("space_before_pt") is not None:
        spacing.set(wtag("before"), str(int(float(effective["space_before_pt"]) * 20)))

    if effective.get("space_after_pt") is not None:
        spacing.set(wtag("after"), str(int(float(effective["space_after_pt"]) * 20)))


def _apply_run_style(r: etree._Element, effective: dict) -> None:
    """Áp dụng font, cỡ chữ, kiểu chữ và màu sắc vào phần tử w:rPr."""
    # Chuẩn OOXML bắt buộc <w:rPr> phải đứng đầu trong <w:r> (trước <w:t>).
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
        # Phải gán đủ ascii, hAnsi, eastAsia, cs để cả tiếng Việt Unicode đều đúng font.
        rFonts.set(wtag("ascii"), font)
        rFonts.set(wtag("hAnsi"), font)
        rFonts.set(wtag("eastAsia"), font)
        rFonts.set(wtag("cs"), font)

    # Cỡ chữ trong OOXML tính bằng half-points (12pt -> 24) cho cả sz và szCs.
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
    """Apply text color. None hoặc AUTO → xóa tag. Hex cụ thể (kể cả 000000) → ghi tag explicit."""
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
    """Bật/tắt element trong rPr. False → xóa tag hoàn toàn."""
    if value is None:
        return
    existing = rPr.find(wtag(tag))
    if value:
        if existing is None:
            etree.SubElement(rPr, wtag(tag))
        else:
            existing.set(wtag("val"), "1")
        return
    if existing is not None:
        rPr.remove(existing)


def _toggle_underline(rPr: etree._Element, value: bool | None) -> None:
    """Bật/tắt gạch chân trong rPr. False → xóa tag u hoàn toàn."""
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
    """Phân tích cú pháp XML snippet và chèn trước thẻ sectPr."""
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
    """Cập nhật phần nhãn tiêu đề trong XML snippet theo tên tiểu mục mới."""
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


def _prepend_position_to_xml(xml_string: str, position: int | None) -> str:
    """Chèn số thứ tự vào đầu run đầu tiên của đoạn văn bản."""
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
            if re.match(r"^\d+[\.\)\-]\s+", t_text.strip()):
                break
            t_els[0].text = f"{position}. {t_text}"
            break
        return "".join(
            etree.tostring(child, encoding="utf-8").decode("utf-8")
            for child in root
        )
    except Exception:
        return xml_string


def _split_placeholder_run(p: etree._Element, run: etree._Element, text: str) -> etree._Element | None:
    """Tách run chứa cả nhãn và placeholder {{...}} thành hai run."""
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
    """Phân tách các run trong đoạn thành nhóm tiêu đề và nội dung."""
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
    """Apply style cho 1 paragraph và các runs bên trong theo vai trò title/content."""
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
    """Chuẩn hóa styles đầu vào hỗ trợ cả 2, 3 và 4 arguments."""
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
    """Áp dụng style tiêu đề và nội dung cho đoạn XML snippet."""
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
    """Extract title_style và content_style từ schema cũ hoặc mới."""
    cfg = style_config or {}
    has_new_schema = "title_style" in cfg or "content_style" in cfg
    if has_new_schema:
        return (
            dict(cfg.get("title_style") or {}),
            dict(cfg.get("content_style") or {}),
        )
    return ({}, dict(cfg))
