app_name = 'clients'

from django.urls import path

from core.views import section_page

urlpatterns = [
    path('', section_page, {'section': 'clients'}, name='index'),
]
