from django.contrib import admin
from .models import Diamond, ShapeImage, BulkImportHistory

@admin.register(Diamond)
class DiamondAdmin(admin.ModelAdmin):
    list_display = ('stock_id', 'shape', 'ct', 'color', 'clarity', 'price_per_rate', 'sale_amt', 'status', 'lab', 'cert_number')
    list_filter = ('shape', 'color', 'clarity', 'status', 'lab')
    search_fields = ('stock_id', 'cert_number', 'vendor__name', 'vendor__code')

@admin.register(ShapeImage)
class ShapeImageAdmin(admin.ModelAdmin):
    list_display = ('shape', 'image_url', 'created_at')
    search_fields = ('shape',)

@admin.register(BulkImportHistory)
class BulkImportHistoryAdmin(admin.ModelAdmin):
    list_display = ('vendor', 'timestamp', 'filename', 'inserted_count', 'updated_count', 'deleted_count', 'imported_count', 'user')
    list_filter = ('vendor', 'timestamp', 'user')
    search_fields = ('filename', 'vendor__name', 'vendor__code')

