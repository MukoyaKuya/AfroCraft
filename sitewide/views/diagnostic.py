from django.shortcuts import render


def template_test_view(request):
    context = {
        'test_variable': 'TEMPLATE_RENDERING_WORKS',
        'test_number': 42,
        'test_list': ['item1', 'item2', 'item3'],
    }
    return render(request, 'diagnostic/template_test.html', context)


def simple_test_view(request):
    return render(request, 'diagnostic/simple_test.html', {'test': 'SUCCESS'})
