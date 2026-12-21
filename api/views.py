from django.shortcuts import render


def api_docs_view(request):
    """Render the enhanced API documentation page with Swagger UI."""
    return render(request, 'api/docs.html')
