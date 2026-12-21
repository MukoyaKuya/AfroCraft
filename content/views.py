import logging

from django.contrib.sites.shortcuts import get_current_site
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.template import loader

from content.models import Article

logger = logging.getLogger(__name__)


def _get_request_id(request) -> str | None:
    """Extract request_id attached by RequestIDMiddleware."""
    return getattr(request, "request_id", None)


def article_list_view(request):
    """List all published articles with category filtering."""
    request_id = _get_request_id(request)
    category = request.GET.get('category')
    logger.info(
        "Article list view category=%s request_id=%s",
        category or "all", request_id,
    )
    articles = Article.objects.filter(is_published=True).order_by('-created_at')

    if category:
        articles = articles.filter(category=category)

    # Pagination
    paginator = Paginator(articles, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'articles/list.html', {
        'articles': page_obj,
        'current_category': category,
        'categories': Article.Category.choices
    })


def article_detail_view(request, slug):
    """View single article detail."""
    request_id = _get_request_id(request)
    logger.info(
        "Article detail view slug=%s request_id=%s",
        slug, request_id,
    )
    article = get_object_or_404(Article, slug=slug, is_published=True)

    # Increment view count
    article.views += 1
    article.save(update_fields=['views'])

    # Get related articles (same author or recently published)
    related = Article.objects.filter(
        is_published=True
    ).exclude(pk=article.pk).order_by('-created_at')[:4]

    return render(request, 'articles/detail.html', {
        'article': article,
        'related_articles': related
    })


def terms_view(request):
    """Terms of Service page."""
    return render(request, 'legal/terms.html')


def privacy_view(request):
    """Privacy Policy page."""
    return render(request, 'legal/privacy.html')


def disclaimer_view(request):
    """Disclaimer page."""
    return render(request, 'legal/disclaimer.html')


def faq_view(request):
    """Frequently asked questions about using Ujuzi.Space."""
    return render(request, 'legal/faq.html')


def verification_process_view(request):
    """Verification process - how we verify creators."""
    return render(request, 'legal/verification_process.html')


def creator_agreement_view(request):
    """Creator Agreement page."""
    return render(request, 'legal/creator_agreement.html')


def client_protection_view(request):
    """Client Protection Policy page."""
    return render(request, 'legal/client_protection.html')


def dispute_resolution_view(request):
    """Dispute Resolution Process page."""
    return render(request, 'legal/dispute_resolution.html')


def how_payments_work_view(request):
    """How Payments Work guide."""
    return render(request, 'info/how_payments_work.html')


def booking_guide_view(request):
    """Booking Guide page."""
    return render(request, 'info/booking_guide.html')


def data_security_view(request):
    """Data Security & Privacy commitment page."""
    return render(request, 'info/data_security.html')


def payout_guide_view(request):
    """Creator Payout Guide page."""
    return render(request, 'info/payout_guide.html')


def robots_view(request):
    """Serve robots.txt dynamically."""
    template = loader.get_template('seo/robots.txt')
    site_url = f"{request.scheme}://{get_current_site(request).domain}"

    context = {'site_url': site_url}
    return HttpResponse(template.render(context), content_type="text/plain")


def sitemap_view(request):
    """Serve sitemap.xml dynamically."""
    template = loader.get_template('seo/sitemap.xml')
    site_url = f"{request.scheme}://{get_current_site(request).domain}"

    context = {'site_url': site_url}
    return HttpResponse(template.render(context), content_type="application/xml")
