app_name = 'caisse'

from django.urls import path

from . import views

urlpatterns = [
    path('', views.cash_register, name='index'),
    path('cloture/', views.cash_closing, name='cash_closing'),
    path('mouvements/<int:movement_id>/annuler/', views.cancel_cash_movement, name='cancel_cash_movement'),
    path('commissions/', views.commission_list, name='commissions'),
    path('commissions/paiement/', views.commission_payment, name='commission_payment'),
    path('commissions/lignes/<int:line_id>/annuler/', views.cancel_commission, name='cancel_commission'),
    path('commissions/paiements/<int:payment_id>/annuler/', views.cancel_commission_payment, name='cancel_commission_payment'),
    path('commissions/<int:employee_id>/', views.commission_detail, name='commission_detail'),
    path('depenses/', views.expense_list, name='depenses'),
    path('depenses/nouveau/', views.expense_create, name='expense_create'),
    path('depenses/<int:movement_id>/', views.expense_detail, name='expense_detail'),
]
