# jobs/views/__init__.py
# Re-export all view functions and decorators for backward compatibility
from jobs.views.listings import (
    apply_job_view,
    careers_view,
    job_detail_view,
    jobs_list_view,
)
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
    submit_proposal_view,
    withdraw_proposal_view,
)

__all__ = [
    "apply_job_view",
    "cancel_job_view",
    "careers_view",
    "complete_job_view",
    "edit_job_view",
    "job_detail_view",
    "jobs_list_view",
    "manage_proposal_view",
    "my_proposals_view",
    "post_job_view",
    "review_job_view",
    "submit_proposal_view",
    "withdraw_proposal_view",
]
