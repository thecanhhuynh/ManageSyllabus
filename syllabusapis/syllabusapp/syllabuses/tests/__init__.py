"""Package syllabuses.tests chứa các bộ kiểm thử được chia nhỏ theo chức năng và phân loại Positive / Negative."""

from .auth.test_auth_positive import *
from .auth.test_auth_negative import *
from .docx_cleaner.test_docx_cleaner_positive import *
from .docx_cleaner.test_docx_cleaner_negative import *
from .xml_injector.test_xml_injector_positive import *
from .xml_injector.test_xml_injector_negative import *
from .docx_renderer.test_docx_renderer_positive import *
from .docx_renderer.test_docx_renderer_negative import *
from .sub_renderers.test_sub_renderers_positive import *
from .sub_renderers.test_sub_renderers_negative import *
from .template_studio.test_template_studio_positive import *
from .template_studio.test_template_studio_negative import *
from .signature.test_signature_positive import *
from .signature.test_signature_negative import *
from .teaching_activity.test_teaching_activity_positive import *
from .teaching_activity.test_teaching_activity_negative import *
from .notifications.test_notifications_positive import *
from .notifications.test_notifications_negative import *
