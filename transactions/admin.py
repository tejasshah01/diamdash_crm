from django.contrib import admin
from .models import Memo, MemoItem, Invoice, CreditDebitNote

class MemoItemInline(admin.TabularInline):
    model = MemoItem
    extra = 1

@admin.register(Memo)
class MemoAdmin(admin.ModelAdmin):
    list_display = ('memo_id', 'contact', 'memo_type', 'date_issued', 'due_date')
    list_filter = ('memo_type', 'date_issued')
    search_fields = ('memo_id', 'contact__name', 'contact__code')
    inlines = [MemoItemInline]

@admin.register(MemoItem)
class MemoItemAdmin(admin.ModelAdmin):
    list_display = ('memo', 'diamond', 'status', 'date_updated')
    list_filter = ('status', 'date_updated')
    search_fields = ('memo__memo_id', 'diamond__stock_id')

@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ('invoice_id', 'contact', 'invoice_type', 'status', 'date_issued', 'total_amount', 'paid_amount')
    list_filter = ('invoice_type', 'status', 'date_issued')
    search_fields = ('invoice_id', 'contact__name', 'contact__code')
    filter_horizontal = ('stones',)

@admin.register(CreditDebitNote)
class CreditDebitNoteAdmin(admin.ModelAdmin):
    list_display = ('note_id', 'contact', 'note_type', 'amount', 'date', 'invoice')
    list_filter = ('note_type', 'date')
    search_fields = ('note_id', 'contact__name', 'contact__code', 'reason')
