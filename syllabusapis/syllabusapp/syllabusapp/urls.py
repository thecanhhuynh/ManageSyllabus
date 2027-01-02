from django.conf import settings
from django.urls import path, include, re_path
from django.views.static import serve
from drf_yasg import openapi
from drf_yasg.views import get_schema_view
from rest_framework import permissions

from syllabuses.admin import admin_site
from syllabuses.views import CustomOauth2TokenView, prometheus_metrics_view

schema_view = get_schema_view(
    openapi.Info(
        title="Syllabus API",
        default_version='v1',
        description="APIs for Syllabus App",
        contact=openapi.Contact(email="huynhthecanhpvh@gmail.com"),
        license=openapi.License(name="canhou2026"),
    ),
    public=True,
    permission_classes=(permissions.AllowAny,),
)

urlpatterns = [
    path('', include('syllabuses.urls')),
    path('admin/', admin_site.urls),
    re_path(r'^ckeditor/', include('ckeditor_uploader.urls')),
    re_path(r'^swagger(?P<format>\.json|\.yaml)$', schema_view.without_ui(cache_timeout=0), name='schema-json'),
    re_path(r'^swagger/$', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    re_path(r'^redoc/$', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
    path('o/token/', CustomOauth2TokenView.as_view(), name='token'),
    path('o/', include('oauth2_provider.urls',
                       namespace='oauth2_provider')),
    path('metrics/', prometheus_metrics_view, name='prometheus-metrics'),
    re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
    re_path(r'^static/(?P<path>.*)$', serve, {'document_root': settings.STATIC_ROOT}),
]
