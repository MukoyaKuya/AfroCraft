from django.urls import path

from . import views

urlpatterns = [
    path("creators/<int:creator_id>/retainer/", views.retainer_plans_view, name="creator_retainer_plans"),
    path("retainer/<int:plan_id>/subscribe/", views.subscribe_retainer_view, name="subscribe_retainer"),
    path("dashboard/my-retainers/", views.my_retainers_view, name="my_retainers"),
    path("creator/retainer/manage/", views.creator_manage_retainer_plans_view, name="manage_retainer_plans"),
]

