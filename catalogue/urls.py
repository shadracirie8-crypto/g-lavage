app_name = 'catalogue'

from django.urls import path

from . import views

urlpatterns = [
    path('', views.service_list, name='index'),
    path('nouveau/', views.service_create, name='create'),
    path('categories/ajout-rapide/', views.category_quick_create, name='category_quick_create'),
    path('<int:pk>/', views.service_detail, name='detail'),
    path('<int:pk>/modifier/', views.service_update, name='update'),
    path('<int:pk>/supprimer/', views.service_delete_or_deactivate, name='delete_or_deactivate'),
]
