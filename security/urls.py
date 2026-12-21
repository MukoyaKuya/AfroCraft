from django.urls import path

from security import views

urlpatterns = [
    path('report/user/<int:user_id>/', views.report_user_view, name='report_user'),
]
