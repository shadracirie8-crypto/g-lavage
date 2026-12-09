app_name = 'lavages'

from django.urls import path

from . import views

urlpatterns = [
    path('suivi/<uuid:tracking_token>/', views.public_wash_tracking, name='public_tracking'),
    path('', views.wash_list, name='index'),
    path('nouveau/', views.create_wash, name='create'),
    path('<int:pk>/', views.wash_detail, name='detail'),
    path('<int:pk>/encaisser/', views.record_wash_payment, name='record_payment'),
    path('<int:pk>/recu/', views.wash_receipt, name='receipt'),
    path('<int:pk>/etat/', views.advance_wash_status, name='advance_status'),
    path('<int:pk>/supprimer/', views.delete_or_cancel_wash, name='delete_or_cancel'),
]
