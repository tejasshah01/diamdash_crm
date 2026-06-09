from django.urls import path
from . import views

app_name = 'transactions'

urlpatterns = [
    # Memos
    path('memos/', views.memo_list, name='memo_list'),
    path('purchase-memos/', views.purchase_memo_list, name='purchase_memo_list'),
    path('memos/create/', views.memo_create, name='memo_create'),
    path('memos/api/diamonds/', views.available_diamonds_api, name='available_diamonds_api'),
    path('memos/<str:memo_id>/preview/', views.memo_pdf_preview, name='memo_pdf_preview'),
    path('memos/<str:memo_id>/return/<int:diamond_id>/', views.memo_return_stone, name='memo_return_stone'),
    path('memos/<str:memo_id>/convert/<int:diamond_id>/', views.memo_convert_to_sale, name='memo_convert_to_sale'),

    # Invoices
    path('invoices/', views.invoice_list, name='invoice_list'),
    path('purchase-invoices/', views.purchase_invoice_list, name='purchase_invoice_list'),
    path('invoices/create/', views.invoice_create, name='invoice_create'),

    # Credit & Debit Notes
    path('credit-debit-notes/', views.credit_debit_list, name='credit_debit_list'),
    path('credit-debit-notes/create/', views.credit_debit_create, name='credit_debit_create'),
]
