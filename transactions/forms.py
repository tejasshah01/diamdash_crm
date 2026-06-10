from django import forms
from .models import Memo, Invoice, CreditDebitNote
from contacts.models import Contact
from inventory.models import Diamond

class MemoForm(forms.ModelForm):
    class Meta:
        model = Memo
        fields = [
            'memo_id', 'contact', 'memo_type', 'memo_for', 
            'date_issued', 'due_date', 'discount_value', 
            'discount_type', 'gross_total', 'net_total', 'remarks'
        ]
        widgets = {
            'memo_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. MEM-2026-0046'}),
            'contact': forms.Select(attrs={'class': 'form-control'}),
            'memo_type': forms.Select(attrs={'class': 'form-control'}),
            'memo_for': forms.Select(attrs={'class': 'form-control'}),
            'date_issued': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'due_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'discount_value': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'discount_type': forms.Select(choices=[('percent', '%'), ('amount', '$')], attrs={'class': 'form-control'}),
            'gross_total': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'readonly': 'readonly'}),
            'net_total': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'readonly': 'readonly'}),
            'remarks': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        memo_type = self.initial.get('memo_type') or (self.instance.memo_type if self.instance and self.instance.pk else 'Sales')
        if memo_type == 'Purchase':
            self.fields['contact'].queryset = Contact.objects.filter(contact_type='Vendor').order_by('name')
        else:
            self.fields['contact'].queryset = Contact.objects.exclude(contact_type='Vendor').order_by('name')


class InvoiceForm(forms.ModelForm):
    stone_ids = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control', 
            'rows': 3, 
            'placeholder': 'Enter comma-separated Stock IDs (e.g. D-2026-102, D-2026-103)'
        }),
        required=False,
        help_text="Provide stock IDs of diamonds, or leave blank if converting from a memo."
    )

    class Meta:
        model = Invoice
        fields = ['invoice_id', 'contact', 'invoice_type', 'status', 'date_issued', 'due_date', 'total_amount', 'paid_amount', 'remarks']
        widgets = {
            'invoice_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. INV-2026-0013'}),
            'contact': forms.Select(attrs={'class': 'form-control'}),
            'invoice_type': forms.Select(attrs={'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-control'}),
            'date_issued': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'due_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'total_amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'paid_amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'remarks': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

    def clean_stone_ids(self):
        stone_ids_raw = self.cleaned_data.get('stone_ids', '')
        if not stone_ids_raw:
            return []
        stock_ids = [s.strip() for s in stone_ids_raw.replace('\n', ',').split(',') if s.strip()]
        
        found_stones = Diamond.objects.filter(stock_id__in=stock_ids)
        found_stock_ids = set(found_stones.values_list('stock_id', flat=True))
        missing_ids = set(stock_ids) - found_stock_ids
        if missing_ids:
            raise forms.ValidationError(f"Stones not found in database: {', '.join(missing_ids)}")
            
        return stock_ids


class CreditDebitNoteForm(forms.ModelForm):
    class Meta:
        model = CreditDebitNote
        fields = ['note_id', 'contact', 'note_type', 'amount', 'date', 'invoice', 'reason']
        widgets = {
            'note_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. CDN-2026-0001'}),
            'contact': forms.Select(attrs={'class': 'form-control'}),
            'note_type': forms.Select(attrs={'class': 'form-control'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'invoice': forms.Select(attrs={'class': 'form-control'}),
            'reason': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }
