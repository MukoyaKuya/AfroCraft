from django.shortcuts import get_object_or_404
from ninja import Router
from ninja.pagination import LimitOffsetPagination, paginate

from api.audit import QUESTION_LISTED, QUESTION_VIEWED, audit
from api.schemas import QuestionDetailOutput, QuestionListOutput
from community.models import Question

router = Router()


@router.get("/", response=list[QuestionListOutput])
@paginate(LimitOffsetPagination)
def list_questions(request, skill_category: str | None = None):
    """Retrieve all community Q&A questions with optional skill category filtering."""
    queryset = Question.objects.select_related("author").all().order_by("-created_at", "-id")
    if skill_category:
        queryset = queryset.filter(skill_category=skill_category)
    
    audit(request, QUESTION_LISTED, "Question", "bulk",
          details={"skill_category": skill_category, "count": queryset.count()})
    return queryset


@router.get("/{int:question_id}/", response=QuestionDetailOutput)
def get_question(request, question_id: int):
    """Retrieve details of a specific community Q&A question."""
    q = get_object_or_404(Question.objects.select_related("author"), id=question_id)
    # Increment views
    Question.objects.filter(id=question_id).update(views=q.views + 1)
    audit(request, QUESTION_VIEWED, "Question", question_id)
    
    return {
        "id": q.id,
        "title": q.title,
        "content": q.content,
        "author_name": q.author.get_full_name() or q.author.username,
        "skill_category": q.get_skill_category_display() if q.skill_category else None,
        "created_at": q.created_at,
        "answers_count": q.answer_count,
        "views_count": q.views + 1,
    }
