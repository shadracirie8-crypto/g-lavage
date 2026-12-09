app_name = 'rapports'

from django.urls import path

from . import views

urlpatterns = [
    path('', views.index, name='index'),
]
