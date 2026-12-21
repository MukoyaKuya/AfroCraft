from django.urls import path

from profiles.views.agency import agency_assign_project_view, agency_dashboard_view, agency_manage_profile_view
from profiles.views.dashboard import creator_analytics_view, dashboard_view
from profiles.views.detail import (
    creator_detail_view,
    get_user_card_view,
    public_profile_view,
    submit_recommendation_view,
)
from profiles.views.directory import (
    agencies_directory_view,
    agencies_list_view,
    agency_detail_view,
    agency_request_view,
    creator_directory_view,
)
from profiles.views.editing import (
    account_settings_view,
    client_edit_profile_view,
    edit_profile_view,
    saved_creators_view,
    toggle_save_creator_view,
)

urlpatterns = [
    # ── Creator / Professional Directory & Detail ──────────
    path("creators/", creator_directory_view, name="creators_directory"),
    path("creators/<int:pk>/", creator_detail_view, name="creator_detail"),
    path("creators/<int:pk>/recommend/", submit_recommendation_view, name="creator_submit_recommendation"),
    path("creators/<int:pk>/toggle-save/", toggle_save_creator_view, name="creator_toggle_save"),

    # ── Agencies & Studios ─────────────────────────────────
    path("agencies/", agencies_list_view, name="agencies_list"),
    path("agencies/directory/", agencies_directory_view, name="agencies_directory"),
    path("agencies/request/", agency_request_view, name="agency_request"),
    path("agencies/<int:pk>/", agency_detail_view, name="agency_detail"),



    # ── Dashboard & Profile Management ─────────────────────
    path("dashboard/", dashboard_view, name="dashboard"),
    path("dashboard/edit-profile/", edit_profile_view, name="edit_profile"),
    path("dashboard/edit-profile/client/", client_edit_profile_view, name="client_edit_profile"),
    path("dashboard/settings/", account_settings_view, name="account_settings"),
    path("dashboard/saved-creators/", saved_creators_view, name="saved_creators"),
    path("dashboard/analytics/", creator_analytics_view, name="creator_analytics"),

    # ── Public Profile ─────────────────────────────────────
    path("profile/<str:username>/", public_profile_view, name="public_profile"),
    path("web/user-card/<str:username>/", get_user_card_view, name="get_user_card"),

    # ── Agency Portal ─────────────────────────────────────────
    path("dashboard/agency/", agency_dashboard_view, name="agency_dashboard"),
    path("dashboard/agency/assign/", agency_assign_project_view, name="agency_assign_project"),
    path("dashboard/agency/profile/", agency_manage_profile_view, name="agency_manage_profile"),
]
