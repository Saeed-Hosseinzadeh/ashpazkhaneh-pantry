from django.urls import path

from apps.kitchen import catalog_preview

urlpatterns = [
    path("", catalog_preview.home, name="preview-home"),
    path("recipes/<str:recipe_id>/", catalog_preview.detail, name="preview-detail"),
]
