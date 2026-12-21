from django.urls import path

from . import views

urlpatterns = [
    path("secure/vault/", views.document_list_view, name="document_list"),
    path("secure/vault/upload/", views.document_upload_view, name="document_upload"),
    path("secure/vault/<int:doc_id>/", views.document_detail_view, name="document_detail"),
    path("secure/vault/<int:doc_id>/download/", views.document_download_view, name="document_download"),
    path("secure/vault/<int:doc_id>/rename/", views.document_rename_view, name="document_rename"),
    path("secure/vault/<int:doc_id>/share/", views.document_share_view, name="document_share"),
    path("secure/vault/<int:doc_id>/share/revoke/", views.document_unshare_view, name="document_unshare"),
    path("secure/vault/<int:doc_id>/delete/", views.document_delete_view, name="document_delete"),
    path("secure/vault/shared/<str:token>/", views.document_shared_view, name="document_shared"),
    path("secure/vault/shared/<str:token>/download/", views.document_shared_download_view, name="document_shared_download"),
    path("ai/document-review/", views.document_review_view, name="ai_document_review"),
    path("ai/document-review/status/<int:request_id>/", views.document_review_status, name="ai_document_review_status"),
]
