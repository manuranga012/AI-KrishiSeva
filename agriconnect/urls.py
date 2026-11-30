from django.contrib import admin
from django.urls import include, path

from core.views_pages import protected_media_view

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("media/<path:file_path>", protected_media_view, name="protected_media"),
    path("", include("core.urls")),
]
