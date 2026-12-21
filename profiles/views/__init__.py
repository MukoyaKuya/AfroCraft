# profiles/views/__init__.py
# Re-export all view functions and decorators for backward compatibility
from profiles.views.agency import (
    agency_assign_project_view,
    agency_dashboard_view,
    agency_manage_profile_view,
)
from profiles.views.dashboard import (
    creator_analytics_view,
    dashboard_view,
)
from profiles.views.detail import (
    creator_detail_view,
    get_user_card_view,
    public_profile_view,
    submit_recommendation_view,
)
from profiles.views.directory import (
    AGENCY_SKILL_CATEGORIES,
    _agencies_context,
    agencies_directory_view,
    agencies_list_view,
    agency_detail_view,
    agency_request_view,
    creator_directory_view,
    services_view,
)
from profiles.views.editing import (
    account_settings_view,
    client_edit_profile_view,
    edit_profile_view,
    saved_creators_view,
    toggle_save_creator_view,
)
from profiles.views.utils import _get_request_id, agency_admin_required

__all__ = [
    "AGENCY_SKILL_CATEGORIES",
    "_get_request_id",
    "_agencies_context",
    "account_settings_view",
    "creator_analytics_view",
    "agencies_directory_view",
    "agencies_list_view",
    "agency_detail_view",
    "agency_request_view",
    "client_edit_profile_view",
    "dashboard_view",
    "edit_profile_view",
    "agency_admin_required",
    "agency_assign_project_view",
    "agency_dashboard_view",
    "agency_manage_profile_view",
    "get_user_card_view",
    "creator_detail_view",
    "creator_directory_view",
    "public_profile_view",
    "saved_creators_view",
    "services_view",
    "submit_recommendation_view",
    "toggle_save_creator_view",
]
