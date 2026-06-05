from django.urls import path
from . import views

app_name = 'inventory'

urlpatterns = [
    path('', views.DiamondListView.as_view(), name='list'),
    path('add/', views.DiamondCreateView.as_view(), name='create'),
    path('update-price/', views.UpdatePriceView.as_view(), name='update_price'),
]
