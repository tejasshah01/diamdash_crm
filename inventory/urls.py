from django.urls import path
from . import views
from . import views_bulk

app_name = 'inventory'

urlpatterns = [
    path('', views.DiamondListView.as_view(), name='list'),
    path('add/', views.DiamondCreateView.as_view(), name='create'),
    path('update-price/', views.UpdatePriceView.as_view(), name='update_price'),
    path('bulk-import/', views_bulk.BulkImportView.as_view(), name='bulk_import'),
    path('bulk-import/history/', views_bulk.BulkImportHistoryView.as_view(), name='bulk_import_history'),
]
