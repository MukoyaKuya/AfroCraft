from decimal import Decimal

from django.db.models import Q
from ninja import Router
from ninja.pagination import LimitOffsetPagination, paginate

from api.audit import JOB_CREATED, JOB_LISTED, audit
from api.auth import JWTAuth
from api.errors import APIHttpError, ErrorCode
from api.idempotency import idempotent_api_action
from api.ratelimit import api_rate_limit
from api.schemas import JobInput, JobOutput
from jobs.models import Job
from jobs.services import create_job as create_job_service
from users.models import User

router = Router(auth=JWTAuth())


def _legacy_budget_value(job):
    amount = job.budget_max or job.budget_min
    return int(amount) if amount is not None else None


def _money_value(amount):
    return f"{amount:.2f}" if amount is not None else None


def _job_payload(job):
    return {
        "id": job.id,
        "title": job.title,
        "description": job.description,
        "job_type": job.job_type,
        "skill_category": job.get_skill_category_display(),
        "county": job.get_county_display(),
        "budget": _legacy_budget_value(job),
        "budget_type": job.budget_type,
        "budget_min": _money_value(job.budget_min),
        "budget_max": _money_value(job.budget_max),
        "budget_display": job.budget_display,
        "deadline": job.deadline,
        "urgency": job.urgency,
        "status": job.status,
        "client_name": job.client.get_full_name() or job.client.username,
        "created_at": job.created_at,
    }


@router.get("/", response=list[JobOutput])
@paginate(LimitOffsetPagination)
def list_jobs(request):
    """Retrieve list of jobs."""
    user = request.auth
    queryset = Job.objects.select_related("client").order_by("-created_at", "-id")

    if user.role == User.Role.CLIENT:
        queryset = queryset.filter(Q(client=user) | Q(status=Job.Status.OPEN))
    elif user.is_creator:
        queryset = queryset.filter(status=Job.Status.OPEN)
    else:
        queryset = queryset.none()
    
    audit(request, JOB_LISTED, "Job", "bulk", details={"count": queryset.count()})
    return queryset


@router.post("/", response=JobOutput)
@idempotent_api_action("api:create-job")
@api_rate_limit(key="user", rate="5/m")
def create_job(request, payload: JobInput):
    """Post a new job request."""
    user = request.auth
    if user.role != User.Role.CLIENT:
        raise APIHttpError(403, "Only clients can post jobs.", error_code=ErrorCode.PERMISSION_CLIENT_ONLY)

    budget_min = payload.budget_min
    budget_max = payload.budget_max
    if payload.budget is not None and budget_min is None and budget_max is None:
        budget_min = Decimal(str(payload.budget))
        budget_max = Decimal(str(payload.budget))

    # NOTE: Do NOT mutate request.user here. AuditService reads request.auth
    # automatically for API requests (see security/audit_service.py:61-66).
    job = create_job_service(
        request=request,
        client=user,
        data={
            "title": payload.title,
            "description": payload.description,
            "job_type": payload.job_type,
            "skill_category": payload.skill_category,
            "county": payload.county,
            "budget_type": payload.budget_type,
            "budget_min": budget_min,
            "budget_max": budget_max,
            "deadline": payload.deadline,
            "urgency": payload.urgency,
        },
    )
    
    audit(request, JOB_CREATED, "Job", job.id,
          details={"title": payload.title, "skill_category": payload.skill_category})
    return _job_payload(job)
