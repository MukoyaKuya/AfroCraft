from django.urls import path

from . import views

urlpatterns = [
    path("portal/admin/login/", views.admin_login_view, name="admin_login"),
    path("portal/admin/", views.admin_dashboard_view, name="admin_dashboard"),
    path("portal/admin/payouts/", views.admin_payouts_view, name="admin_payouts"),
    path("portal/admin/escrow/", views.escrow_dashboard_view, name="escrow_dashboard"),
    path("portal/admin/escrow/milestone-action/", views.escrow_milestone_action_view, name="escrow_milestone_action"),
    path("portal/admin/users/", views.admin_users_view, name="admin_users"),
    path("portal/admin/agencies/", views.admin_agencies_view, name="admin_agencies"),
    path("portal/admin/verifications/", views.admin_verifications_view, name="admin_verifications"),
    path("portal/admin/analytics/", views.admin_analytics_view, name="admin_analytics"),
    path("portal/admin/appointments/", views.admin_appointments_view, name="admin_appointments"),
    path("portal/admin/reports/", views.admin_reports_view, name="admin_reports"),
]

