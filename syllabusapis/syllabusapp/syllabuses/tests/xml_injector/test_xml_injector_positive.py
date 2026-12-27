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


_W_STYLES_NS = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'

def _wts(name):
    return f'{{{_W_STYLES_NS}}}{name}'

def _build_docx_with_styles(styles_xml_body: str) -> bytes:
    W = _W_STYLES_NS
    full_styles = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:styles xmlns:w="{W}">'
        f'{styles_xml_body}'
        f'</w:styles>'
    ).encode('utf-8')

    minimal_doc = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W}"><w:body/></w:document>'
    ).encode('utf-8')

    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w') as z:
        z.writestr('word/document.xml', minimal_doc)
        z.writestr('word/styles.xml', full_styles)
        z.writestr('[Content_Types].xml', '<Types/>')
    return output.getvalue()

def _parse_styles_xml(docx_buf: io.BytesIO) -> etree._Element:
    docx_buf.seek(0)
    with zipfile.ZipFile(docx_buf) as z:
        return etree.fromstring(z.read('word/styles.xml'))

def _find_style(root, style_id: str):
    for s in root.findall(_wts('style')):
        if s.get(_wts('styleId')) == style_id:
            return s
    return None



class TestStylesXmlInjector_Input(TestCase):
    def test_unknown_style_id_is_silently_skipped(self):
        from handlers.styles_xml_injector import StylesXmlInjector
        docx = _build_docx_with_styles(
            '<w:style xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" w:styleId="Normal"/>'
        )
        block_layout = {'named_styles': {'X': {'word_style_id': 'DOES_NOT_EXIST', 'font_size_pt': 13}}}
        result = StylesXmlInjector.inject(docx, block_layout)
        self.assertIsNotNone(result)



class TestStylesXmlInjector_FontAndSize(TestCase):
    def _inject_and_get_rPr(self, style_id: str, config: dict):
        from handlers.styles_xml_injector import StylesXmlInjector
        W = _W_STYLES_NS
        styles_body = f'<w:style xmlns:w="{W}" w:styleId="{style_id}"><w:name w:val="test"/></w:style>'
        docx = _build_docx_with_styles(styles_body)
        block_layout = {'named_styles': {'TEST': {**config, 'word_style_id': style_id}}}
        result = StylesXmlInjector.inject(docx, block_layout)
        root = _parse_styles_xml(result)
        style_el = _find_style(root, style_id)
        return style_el.find(_wts('rPr'))
    def test_sets_font_name_on_rFonts(self):
        rPr = self._inject_and_get_rPr('Normal', {'font_name': 'Times New Roman'})
        rFonts = rPr.find(_wts('rFonts'))
        self.assertIsNotNone(rFonts, "w:rFonts không được tạo")
        self.assertEqual(rFonts.get(_wts('ascii')), 'Times New Roman')
        self.assertEqual(rFonts.get(_wts('hAnsi')), 'Times New Roman')
        self.assertEqual(rFonts.get(_wts('cs')), 'Times New Roman')

    def test_sets_font_size_as_half_points(self):
        rPr = self._inject_and_get_rPr('Normal', {'font_size_pt': 13})
        sz = rPr.find(_wts('sz'))
        szCs = rPr.find(_wts('szCs'))
        self.assertIsNotNone(sz)
        self.assertEqual(sz.get(_wts('val')), '26')
        self.assertEqual(szCs.get(_wts('val')), '26')

    def test_replaces_existing_font_size(self):
        from handlers.styles_xml_injector import StylesXmlInjector
        W = _W_STYLES_NS
        styles_body = (
            f'<w:style xmlns:w="{W}" w:styleId="Heading2">'
            f'  <w:rPr><w:sz w:val="32"/><w:szCs w:val="32"/></w:rPr>'
            f'</w:style>'
        )
        docx = _build_docx_with_styles(styles_body)
        block_layout = {'named_styles': {'H': {'word_style_id': 'Heading2', 'font_size_pt': 16}}}
        result = StylesXmlInjector.inject(docx, block_layout)
        root = _parse_styles_xml(result)
        rPr = _find_style(root, 'Heading2').find(_wts('rPr'))
        sz_elements = rPr.findall(_wts('sz'))
        self.assertEqual(len(sz_elements), 1)
        self.assertEqual(sz_elements[0].get(_wts('val')), '32')



class TestStylesXmlInjector_BoldItalic(TestCase):
    def _inject_style(self, existing_rpr_body: str, config: dict):
        from handlers.styles_xml_injector import StylesXmlInjector
        W = _W_STYLES_NS
        styles_body = (
            f'<w:style xmlns:w="{W}" w:styleId="TestStyle">'
            f'  <w:rPr>{existing_rpr_body}</w:rPr>'
            f'</w:style>'
        )
        docx = _build_docx_with_styles(styles_body)
        block_layout = {'named_styles': {'T': {**config, 'word_style_id': 'TestStyle'}}}
        result = StylesXmlInjector.inject(docx, block_layout)
        root = _parse_styles_xml(result)
        return _find_style(root, 'TestStyle').find(_wts('rPr'))
    def test_adds_bold_when_true(self):
        rPr = self._inject_style('', {'bold': True})
        self.assertIsNotNone(rPr.find(_wts('b')), "w:b không được tạo")

    def test_removes_bold_when_false(self):
        W = _W_STYLES_NS
        rPr = self._inject_style(f'<w:b xmlns:w="{W}"/>', {'bold': False})
        self.assertIsNone(rPr.find(_wts('b')), "w:b không bị xóa")

    def test_adds_italic_when_true(self):
        rPr = self._inject_style('', {'italic': True})
        self.assertIsNotNone(rPr.find(_wts('i')), "w:i không được tạo")



class TestStylesXmlInjector_Alignment(TestCase):
    def _inject_and_get_pPr(self, alignment: str, existing_ppr_body: str = ''):
        from handlers.styles_xml_injector import StylesXmlInjector
        W = _W_STYLES_NS
        styles_body = (
            f'<w:style xmlns:w="{W}" w:styleId="MyStyle">'
            f'  <w:pPr>{existing_ppr_body}</w:pPr>'
            f'</w:style>'
        )
        docx = _build_docx_with_styles(styles_body)
        block_layout = {'named_styles': {'X': {'word_style_id': 'MyStyle', 'alignment': alignment}}}
        result = StylesXmlInjector.inject(docx, block_layout)
        root = _parse_styles_xml(result)
        return _find_style(root, 'MyStyle').find(_wts('pPr'))
    def test_justify_maps_to_both(self):
        pPr = self._inject_and_get_pPr('JUSTIFY')
        jc = pPr.find(_wts('jc'))
        self.assertIsNotNone(jc)
        self.assertEqual(jc.get(_wts('val')), 'both')

    def test_center_maps_to_center(self):
        pPr = self._inject_and_get_pPr('CENTER')
        self.assertEqual(pPr.find(_wts('jc')).get(_wts('val')), 'center')

    def test_left_maps_to_left(self):
        pPr = self._inject_and_get_pPr('LEFT')
        self.assertEqual(pPr.find(_wts('jc')).get(_wts('val')), 'left')

    def test_replaces_existing_alignment(self):
        W = _W_STYLES_NS
        pPr = self._inject_and_get_pPr('LEFT', f'<w:jc xmlns:w="{W}" w:val="center"/>')
        jc_elements = pPr.findall(_wts('jc'))
        self.assertEqual(len(jc_elements), 1)
        self.assertEqual(jc_elements[0].get(_wts('val')), 'left')



class TestStylesXmlInjector_Spacing(TestCase):
    def _inject_spacing(self, space_before=None, space_after=None, line_spacing=None):
        from handlers.styles_xml_injector import StylesXmlInjector
        W = _W_STYLES_NS
        styles_body = f'<w:style xmlns:w="{W}" w:styleId="S1"><w:name w:val="s1"/></w:style>'
        docx = _build_docx_with_styles(styles_body)
        config = {'word_style_id': 'S1'}
        if space_before is not None:
            config['space_before_pt'] = space_before
        if space_after is not None:
            config['space_after_pt'] = space_after
        if line_spacing is not None:
            config['line_spacing'] = line_spacing
        block_layout = {'named_styles': {'X': config}}
        result = StylesXmlInjector.inject(docx, block_layout)
        root = _parse_styles_xml(result)
        pPr = _find_style(root, 'S1').find(_wts('pPr'))
        return pPr.find(_wts('spacing')) if pPr is not None else None
    def test_space_before_converts_pt_to_twips(self):
        spacing = self._inject_spacing(space_before=12)
        self.assertIsNotNone(spacing)
        self.assertEqual(spacing.get(_wts('before')), '240')

    def test_space_after_converts_pt_to_twips(self):
        spacing = self._inject_spacing(space_after=6)
        self.assertEqual(spacing.get(_wts('after')), '120')

    def test_line_spacing_double_is_480(self):
        spacing = self._inject_spacing(line_spacing=2.0)
        self.assertEqual(spacing.get(_wts('line')), '480')
        self.assertEqual(spacing.get(_wts('lineRule')), 'auto')



class TestStylesXmlInjector_Integration(TestCase):
    def test_inject_on_real_template(self):
        import os
        from handlers.styles_xml_injector import StylesXmlInjector

        template_path = os.path.join(
            os.path.dirname(__file__),
            '..', 'media', 'templates', 'docx', 'template_master_final.docx'
        )
        if not os.path.exists(template_path):
            self.skipTest("File template_master_final.docx không tìm thấy")

        with open(template_path, 'rb') as f:
            file_bytes = f.read()

        block_layout = {
            'named_styles': {
                'SYLLABUS_MAIN_HEADING': {
                    'word_style_id': 'Heading2',
                    'font_name': 'Times New Roman',
                    'font_size_pt': 14,
                    'bold': True,
                    'alignment': 'CENTER',
                },
                'SYLLABUS_LIST_ITEM': {
                    'word_style_id': '0text1',
                    'font_name': 'Times New Roman',
                    'font_size_pt': 13,
                    'bold': False,
                    'alignment': 'JUSTIFY',
                    'line_spacing': 2.0,
                },
            }
        }

        result = StylesXmlInjector.inject(file_bytes, block_layout)

        result.seek(0)
        with zipfile.ZipFile(result) as z:
            self.assertIn('word/styles.xml', z.namelist())
            styles_root = etree.fromstring(z.read('word/styles.xml'))

        heading2 = _find_style(styles_root, 'Heading2')
        self.assertIsNotNone(heading2)
        rPr = heading2.find(_wts('rPr'))
        sz = rPr.find(_wts('sz'))
        self.assertEqual(sz.get(_wts('val')), '28')

        rFonts = rPr.find(_wts('rFonts'))
        self.assertEqual(rFonts.get(_wts('ascii')), 'Times New Roman')

        text1 = _find_style(styles_root, '0text1')
        self.assertIsNotNone(text1)
        pPr = text1.find(_wts('pPr'))
        spacing = pPr.find(_wts('spacing'))
        self.assertEqual(spacing.get(_wts('line')), '480')


