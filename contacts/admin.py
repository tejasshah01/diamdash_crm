from django.contrib import admin
from .models import Contact

@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'company', 'contact_type', 'status', 'city')
    list_filter = ('contact_type', 'status', 'city')
    search_fields = ('name', 'code', 'company', 'email', 'phone')
