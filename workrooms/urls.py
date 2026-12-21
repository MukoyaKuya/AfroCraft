from django.urls import path

from . import views

urlpatterns = [
    # ── WorkRooms / Collaborative Spaces ───────────────────
    path("workrooms/", views.workroom_list_view, name="workroom_list"),
    path("workrooms/create/", views.create_workroom_view, name="create_workroom"),
    path("workrooms/<int:room_id>/", views.workroom_detail_view, name="workroom_detail"),
    path("workrooms/<int:room_id>/note/", views.add_work_note_view, name="add_work_note"),
    path("workrooms/<int:room_id>/close/", views.close_workroom_view, name="close_workroom"),
    path("workrooms/<int:room_id>/offline-snapshot.json", views.workroom_offline_snapshot_view, name="workroom_offline_snapshot"),
    path("workrooms/<int:room_id>/call/", views.workroom_consulting_room_view, name="workroom_call"),
]
