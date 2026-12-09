from django.urls import path

from . import views

app_name = 'core'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('connexion/', views.login_view, name='login'),
    path('inscription/', views.owner_registration, name='owner_registration'),
    path('gerant/nouveau/', views.manager_create, name='manager_create'),
    path('mot-de-passe/', views.password_change, name='password_change'),
    path('abonnement/', views.subscription_page, name='subscription'),
    path('operateur/abonnements/', views.operator_subscriptions, name='operator_subscriptions'),
    path('operateur/paiements/<int:payment_id>/', views.operator_payment_action, name='operator_payment_action'),
    path('operateur/', views.operator_dashboard, name='operator_dashboard'),
    path('operateur/audit/', views.operator_audit, name='operator_audit'),
    path('operateur/service-client/', views.operator_support, name='operator_support'),
    path('operateur/service-client/<int:ticket_id>/', views.operator_support_detail, name='operator_support_detail'),
    path('service-client/', views.support_center, name='support_center'),
    path('service-client/<int:ticket_id>/', views.support_ticket_detail, name='support_ticket'),
    path('deconnexion/', views.logout_view, name='logout'),
]
