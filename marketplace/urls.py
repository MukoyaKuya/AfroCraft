from django.urls import path

from . import views

urlpatterns = [
    path("marketplace/", views.template_list_view, name="template_list"),
    path("marketplace/<int:pk>/", views.template_detail_view, name="template_detail"),
    path("marketplace/<int:pk>/download/", views.template_download_view, name="template_download"),
    path("marketplace/<int:pk>/purchase/", views.template_purchase_view, name="template_purchase"),
    path("marketplace/library/", views.my_template_library_view, name="my_template_library"),
    path("marketplace/upload/", views.creator_asset_upload_view, name="creator_asset_upload"),
]

