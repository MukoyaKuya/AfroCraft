from django.urls import path

from jobs.views.listings import apply_job_view, careers_view, job_detail_view, jobs_list_view
from jobs.views.management import (
    cancel_job_view,
    complete_job_view,
    edit_job_view,
    post_job_view,
    review_job_view,
)
from jobs.views.proposals import (
    manage_proposal_view,
    my_proposals_view,
    reject_job_view,
    submit_proposal_view,
    withdraw_proposal_view,
)

urlpatterns = [
    # ── Projects & Jobs Board ──────────────────────────────
    path("projects/", jobs_list_view, name="projects_list"),
    path("projects/post/", post_job_view, name="post_project"),
    path("projects/<int:job_id>/", job_detail_view, name="project_detail"),
    path("projects/<int:job_id>/propose/", submit_proposal_view, name="project_submit_proposal"),
    path("jobs/", jobs_list_view, name="jobs_list"),
    path("jobs/post/", post_job_view, name="post_job"),
    path("jobs/<int:job_id>/", job_detail_view, name="job_detail"),
    path("jobs/<int:job_id>/edit/", edit_job_view, name="edit_job"),
    path("jobs/<int:job_id>/cancel/", cancel_job_view, name="cancel_job"),
    path("jobs/<int:job_id>/propose/", submit_proposal_view, name="submit_proposal"),
    path("jobs/<int:job_id>/reject/", reject_job_view, name="reject_job"),
    path("jobs/<int:job_id>/complete/", complete_job_view, name="complete_job"),
    path("jobs/<int:job_id>/review/", review_job_view, name="review_job"),
    path("proposals/<int:proposal_id>/withdraw/", withdraw_proposal_view, name="withdraw_proposal"),
    path("proposals/<int:proposal_id>/<str:action>/", manage_proposal_view, name="manage_proposal"),
    path("my-proposals/", my_proposals_view, name="my_proposals"),
    # Careers (Ujuzi.Space internal roles)
    path("careers/", careers_view, name="careers"),
    path("careers/apply/<int:job_id>/", apply_job_view, name="apply_job"),
]
