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
    def test_raise_bad_zip_on_invalid_bytes(self):
        from handlers.styles_xml_injector import StylesXmlInjector
        with self.assertRaises(zipfile.BadZipFile):
            StylesXmlInjector.inject(b'invalid zip', {'named_styles': {'X': {'word_style_id': '1'}}})

    def test_raise_value_error_when_no_styles_xml(self):
        from handlers.styles_xml_injector import StylesXmlInjector
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            z.writestr('word/document.xml', '<doc/>')
        with self.assertRaises(ValueError) as ctx:
            StylesXmlInjector.inject(buf.getvalue(), {'named_styles': {'X': {'word_style_id': '1'}}})
        self.assertIn('styles.xml', str(ctx.exception))

    def test_empty_named_styles_returns_original_bytes(self):
        from handlers.styles_xml_injector import StylesXmlInjector
        docx = _build_docx_with_styles('<w:style w:styleId="Normal" xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"/>')
        result = StylesXmlInjector.inject(docx, {'named_styles': {}})
        self.assertIsNotNone(result)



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
    def test_no_bold_by_default(self):
        rPr = self._inject_style('', {'font_size_pt': 13})
        self.assertIsNone(rPr.find(_wts('b')))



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
    def test_no_spacing_element_when_not_configured(self):
        spacing = self._inject_spacing()
        self.assertIsNone(spacing)


