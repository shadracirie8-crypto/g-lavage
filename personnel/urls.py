app_name = 'personnel'

from django.urls import path

from . import views

urlpatterns = [
    path('', views.employee_list, name='index'),
    path('nouveau/', views.employee_create, name='create'),
    path('gerant/identifiants/', views.manager_credentials, name='manager_credentials'),
    path('<int:pk>/', views.employee_detail, name='detail'),
    path('<int:pk>/modifier/', views.employee_update, name='update'),
    path('<int:pk>/supprimer/', views.employee_delete_or_deactivate, name='delete_or_deactivate'),
]
