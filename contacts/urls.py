from django.urls import path
from . import views

app_name = 'contacts'

urlpatterns = [
    path('', views.contacts_list, name='list'),
    path('add/', views.contact_create, name='create'),
    path('ajax-add-vendor/', views.ajax_create_vendor, name='ajax_create_vendor'),
]
