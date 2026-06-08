from django.contrib import admin
from .models import Diamond, ShapeImage

@admin.register(Diamond)
class DiamondAdmin(admin.ModelAdmin):
    list_display = ('stock_id', 'shape', 'ct', 'color', 'clarity', 'price_per_rate', 'sale_amt', 'status', 'lab', 'cert_number')
    list_filter = ('shape', 'color', 'clarity', 'status', 'lab')
    search_fields = ('stock_id', 'cert_number', 'vendor__name', 'vendor__code')

@admin.register(ShapeImage)
class ShapeImageAdmin(admin.ModelAdmin):
    list_display = ('shape', 'image_url', 'created_at')
    search_fields = ('shape',)
