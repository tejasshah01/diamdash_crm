from django.db import models
from contacts.models import Contact
from inventory.models import Diamond

class Memo(models.Model):
    MEMO_TYPES = [
        ('Sales', 'Sales Memo'),
        ('Purchase', 'Purchase Memo'),
    ]

    MEMO_FOR_CHOICES = [
        ('DiamDash', 'DiamDash'),
        ('Rajat Ornaments', 'Rajat Ornaments'),
    ]

    memo_id = models.CharField(max_length=50, unique=True)
    contact = models.ForeignKey(Contact, on_delete=models.CASCADE, related_name='memos')
    memo_type = models.CharField(max_length=20, choices=MEMO_TYPES, default='Sales')
    memo_for = models.CharField(max_length=50, choices=MEMO_FOR_CHOICES, default='DiamDash', null=True, blank=True)
    date_issued = models.DateField()
    due_date = models.DateField(null=True, blank=True)
    stones = models.ManyToManyField(Diamond, through='MemoItem', related_name='memos')
    discount_value = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    discount_type = models.CharField(max_length=20, choices=[('percent', '%'), ('amount', '$')], default='percent')
    gross_total = models.DecimalField(max_digits=15, decimal_places=2, default=0.00)
    net_total = models.DecimalField(max_digits=15, decimal_places=2, default=0.00)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.memo_id} ({self.memo_type}) - {self.contact.name}"


class MemoItem(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Returned', 'Returned'),
        ('Sold', 'Sold'),
    ]

    memo = models.ForeignKey(Memo, on_delete=models.CASCADE, related_name='items')
    diamond = models.ForeignKey(Diamond, on_delete=models.DO_NOTHING, related_name='memo_items')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    
    # Custom / cached fields for the items
    description = models.CharField(max_length=255, null=True, blank=True)
    weight = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    rate = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    amount = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    remarks = models.TextField(null=True, blank=True)
    
    date_updated = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('memo', 'diamond')

    def __str__(self):
        return f"{self.diamond.stock_id or self.diamond.id} on {self.memo.memo_id} ({self.status})"


class Invoice(models.Model):
    INVOICE_TYPES = [
        ('Sales', 'Sales Invoice'),
        ('Purchase', 'Purchase Invoice'),
    ]
    
    STATUS_CHOICES = [
        ('Paid', 'Paid'),
        ('Partial', 'Partial'),
        ('Unpaid', 'Unpaid'),
    ]

    invoice_id = models.CharField(max_length=50, unique=True)
    contact = models.ForeignKey(Contact, on_delete=models.CASCADE, related_name='invoices')
    invoice_type = models.CharField(max_length=20, choices=INVOICE_TYPES, default='Sales')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Unpaid')
    date_issued = models.DateField()
    due_date = models.DateField()
    stones = models.ManyToManyField(Diamond, related_name='invoices')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2)
    paid_amount = models.DecimalField(max_digits=15, decimal_places=2, default=0.00)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def balance_amount(self):
        return self.total_amount - self.paid_amount

    def __str__(self):
        return f"{self.invoice_id} ({self.invoice_type}) - {self.contact.name}"


class CreditDebitNote(models.Model):
    NOTE_TYPES = [
        ('Credit', 'Credit Note'),
        ('Debit', 'Debit Note'),
    ]

    note_id = models.CharField(max_length=50, unique=True)
    contact = models.ForeignKey(Contact, on_delete=models.CASCADE, related_name='credit_debit_notes')
    note_type = models.CharField(max_length=20, choices=NOTE_TYPES, default='Credit')
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    date = models.DateField()
    invoice = models.ForeignKey(Invoice, on_delete=models.SET_NULL, null=True, blank=True, related_name='notes')
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.note_id} ({self.note_type}) - {self.contact.name} - ${self.amount}"
