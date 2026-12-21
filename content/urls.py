from django.urls import path

from content import views

urlpatterns = [
    path('articles/', views.article_list_view, name='article_list'),
    path('articles/<slug:slug>/', views.article_detail_view, name='article_detail'),
    path('legal/terms/', views.terms_view, name='terms_of_service'),
    path('legal/privacy/', views.privacy_view, name='privacy_policy'),
    path('legal/disclaimer/', views.disclaimer_view, name='disclaimer'),
    path('legal/faq/', views.faq_view, name='faq'),
    path('legal/creator-agreement/', views.creator_agreement_view, name='creator_agreement'),
    path('legal/client-protection/', views.client_protection_view, name='client_protection'),
    path('legal/dispute-resolution/', views.dispute_resolution_view, name='dispute_resolution'),
    path('verification-process/', views.verification_process_view, name='verification_process'),
    path('info/how-payments-work/', views.how_payments_work_view, name='how_payments_work'),
    path('info/booking-guide/', views.booking_guide_view, name='booking_guide'),
    path('info/data-security/', views.data_security_view, name='data_security'),
    path('info/payout-guide/', views.payout_guide_view, name='payout_guide'),
    path('robots.txt', views.robots_view, name='robots_txt'),
    path('sitemap.xml', views.sitemap_view, name='sitemap_xml'),
]
