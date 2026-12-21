from django.urls import path

from . import views

urlpatterns = [
    path("", views.services_index_view, name="services"),
    path("manage/", views.manage_services_view, name="manage_services"),
    path("<slug:slug>/", views.service_detail_view, name="service_detail"),
]
