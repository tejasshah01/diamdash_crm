from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.db import transaction
from django.db.models import Sum
from django.contrib.auth.decorators import login_required
from .models import Memo, MemoItem, Invoice, CreditDebitNote
from .forms import MemoForm, InvoiceForm, CreditDebitNoteForm
from inventory.models import Diamond

# Sales Memos List
@login_required
def memo_list(request):
    memos = Memo.objects.filter(memo_type='Sales').order_by('-created_at')
    return render(request, 'transactions/memo_list.html', {'memos': memos})

# Purchase Memos List
@login_required
def purchase_memo_list(request):
    memos = Memo.objects.filter(memo_type='Purchase').order_by('-created_at')
    return render(request, 'transactions/purchase_memo_list.html', {'memos': memos})

# Sales Invoices List
@login_required
def invoice_list(request):
    invoices = Invoice.objects.filter(invoice_type='Sales').order_by('-created_at')
    return render(request, 'transactions/invoice_list.html', {'invoices': invoices})

# Purchase Invoices List
@login_required
def purchase_invoice_list(request):
    invoices = Invoice.objects.filter(invoice_type='Purchase').order_by('-created_at')
    return render(request, 'transactions/purchase_invoice_list.html', {'invoices': invoices})

# Credit & Debit Notes Ledger List
@login_required
def credit_debit_list(request):
    notes = CreditDebitNote.objects.order_by('-created_at')
    
    # Calculate ledger balances per contact
    ledger_balances = []
    from contacts.models import Contact
    for contact in Contact.objects.all():
        # Sales invoices debit customer, payments/credits credit customer
        # For simplicity: Debit Notes & Sales Invoices increase customer balance, Credit Notes & Payments decrease it
        # Let's aggregate for each contact
        sales_inv_total = Invoice.objects.filter(contact=contact, invoice_type='Sales').aggregate(Sum('total_amount'))['total_amount__sum'] or 0
        purchase_inv_total = Invoice.objects.filter(contact=contact, invoice_type='Purchase').aggregate(Sum('total_amount'))['total_amount__sum'] or 0
        
        debits = CreditDebitNote.objects.filter(contact=contact, note_type='Debit').aggregate(Sum('amount'))['amount__sum'] or 0
        credits = CreditDebitNote.objects.filter(contact=contact, note_type='Credit').aggregate(Sum('amount'))['amount__sum'] or 0
        
        # Calculate net balance
        # For Customers: Sales Invoice + Debits - Credits
        # For Vendors: Purchase Invoice + Credits - Debits (amount we owe them)
        if contact.contact_type == 'Vendor':
            net_balance = purchase_inv_total + credits - debits
        else:
            net_balance = sales_inv_total + debits - credits
            
        if net_balance != 0 or sales_inv_total > 0 or purchase_inv_total > 0:
            ledger_balances.append({
                'contact': contact,
                'sales_total': sales_inv_total,
                'purchase_total': purchase_inv_total,
                'balance': net_balance
            })

    context = {
        'notes': notes,
        'ledger_balances': ledger_balances
    }
    return render(request, 'transactions/credit_debit_list.html', context)

# Create Memo
@login_required
def memo_create(request):
    if request.method == 'POST':
        form = MemoForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                memo = form.save()
                stock_ids = form.cleaned_data['stone_ids']
                
                # Fetch diamonds and associate
                diamonds = Diamond.objects.filter(stock_id__in=stock_ids)
                for d in diamonds:
                    MemoItem.objects.create(
                        memo=memo,
                        diamond=d,
                        status='Pending'
                    )
                    # Update diamond status
                    d.status = 'On Memo'
                    d.save()
                    
            if memo.memo_type == 'Sales':
                return redirect('transactions:memo_list')
            else:
                return redirect('transactions:purchase_memo_list')
    else:
        memo_type = request.GET.get('type', 'Sales')
        form = MemoForm(initial={'memo_type': memo_type, 'date_issued': timezone.now().date()})
    return render(request, 'transactions/memo_form.html', {'form': form})

# Create Invoice
@login_required
def invoice_create(request):
    if request.method == 'POST':
        form = InvoiceForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                invoice = form.save()
                stock_ids = form.cleaned_data['stone_ids']
                
                if stock_ids:
                    diamonds = Diamond.objects.filter(stock_id__in=stock_ids)
                    for d in diamonds:
                        invoice.stones.add(d)
                        d.status = 'Sold'
                        d.save()
                        
            if invoice.invoice_type == 'Sales':
                return redirect('transactions:invoice_list')
            else:
                return redirect('transactions:purchase_invoice_list')
    else:
        invoice_type = request.GET.get('type', 'Sales')
        form = InvoiceForm(initial={'invoice_type': invoice_type, 'date_issued': timezone.now().date(), 'due_date': timezone.now().date() + timezone.timedelta(days=30)})
    return render(request, 'transactions/invoice_form.html', {'form': form})

# Create Credit/Debit Note
@login_required
def credit_debit_create(request):
    if request.method == 'POST':
        form = CreditDebitNoteForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('transactions:credit_debit_list')
    else:
        form = CreditDebitNoteForm(initial={'date': timezone.now().date()})
    return render(request, 'transactions/credit_debit_form.html', {'form': form})

# Return specific stone on a Memo to stock
@login_required
def memo_return_stone(request, memo_id, diamond_id):
    memo = get_object_or_404(Memo, memo_id=memo_id)
    item = get_object_or_404(MemoItem, memo=memo, diamond_id=diamond_id)
    diamond = item.diamond
    
    with transaction.atomic():
        item.status = 'Returned'
        item.save()
        
        diamond.status = 'Available'
        diamond.save()
        
    if memo.memo_type == 'Sales':
        return redirect('transactions:memo_list')
    else:
        return redirect('transactions:purchase_memo_list')

# Convert specific stone on a Memo to a Sale (Invoice)
@login_required
def memo_convert_to_sale(request, memo_id, diamond_id):
    memo = get_object_or_404(Memo, memo_id=memo_id)
    item = get_object_or_404(MemoItem, memo=memo, diamond_id=diamond_id)
    diamond = item.diamond
    
    with transaction.atomic():
        item.status = 'Sold'
        item.save()
        
        diamond.status = 'Sold'
        diamond.save()
        
        # Auto-create Invoice
        inv_type = 'Sales' if memo.memo_type == 'Sales' else 'Purchase'
        invoice_id = f"INV-{inv_type[0]}-{timezone.now().strftime('%y%m%d%H%M%S')}"
        total_amt = diamond.sale_amt if inv_type == 'Sales' else (diamond.buyamt or 0)
        
        invoice = Invoice.objects.create(
            invoice_id=invoice_id,
            contact=memo.contact,
            invoice_type=inv_type,
            status='Unpaid',
            date_issued=timezone.now().date(),
            due_date=timezone.now().date() + timezone.timedelta(days=30),
            total_amount=total_amt,
            paid_amount=0,
            remarks=f"Converted from Memo {memo.memo_id} for stone {diamond.stock_id or diamond.id}"
        )
        invoice.stones.add(diamond)
        
    if memo.memo_type == 'Sales':
        return redirect('transactions:invoice_list')
    else:
        return redirect('transactions:purchase_invoice_list')

