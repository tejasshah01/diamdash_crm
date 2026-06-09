from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.db import transaction
from django.db.models import Sum, Q
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from decimal import Decimal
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
                
                # Retrieve individual items from post lists
                item_stock_ids = request.POST.getlist('item_stock_id')
                item_descriptions = request.POST.getlist('item_description')
                item_weights = request.POST.getlist('item_weight')
                item_rates = request.POST.getlist('item_rate')
                item_amounts = request.POST.getlist('item_amount')
                item_remarks = request.POST.getlist('item_remarks')
                
                for stock_id, desc, weight, rate, amt, rem in zip(item_stock_ids, item_descriptions, item_weights, item_rates, item_amounts, item_remarks):
                    stock_id_clean = stock_id.strip()
                    if not stock_id_clean:
                        continue
                        
                    # Find or create/link Diamond
                    try:
                        d = Diamond.objects.get(stock_id=stock_id_clean)
                    except Diamond.DoesNotExist:
                        # Create fallback stone in Diamond model
                        w_val = Decimal(weight) if weight else None
                        r_val = Decimal(rate) if rate else None
                        a_val = Decimal(amt) if amt else None
                        
                        d = Diamond.objects.create(
                            stock_id=stock_id_clean,
                            status='On Memo',
                            shape=desc.split('-')[0].strip() if '-' in desc else 'Round',
                            ct=w_val,
                            price_per_rate=r_val,
                            sale_amt=a_val
                        )
                    
                    # Update status
                    d.status = 'On Memo'
                    d.save()
                    
                    # Create MemoItem
                    MemoItem.objects.create(
                        memo=memo,
                        diamond=d,
                        status='Pending',
                        description=desc.strip(),
                        weight=Decimal(weight) if weight else None,
                        rate=Decimal(rate) if rate else None,
                        amount=Decimal(amt) if amt else None,
                        remarks=rem.strip() if rem else ''
                    )
            
            if memo.memo_type == 'Sales':
                return redirect('transactions:memo_list')
            else:
                return redirect('transactions:purchase_memo_list')
    else:
        memo_type = request.GET.get('type', 'Sales')
        prefix = 'MEM' if memo_type == 'Sales' else 'PMEM'
        now_str = timezone.now().strftime('%Y')
        memo_count = Memo.objects.filter(memo_type=memo_type).count() + 1
        memo_id = f"{prefix}-{now_str}-{memo_count:04d}"
        
        form = MemoForm(initial={
            'memo_type': memo_type,
            'memo_id': memo_id,
            'date_issued': timezone.now().date(),
            'memo_for': 'DiamDash',
            'discount_value': 0.00,
            'discount_type': 'percent',
            'gross_total': 0.00,
            'net_total': 0.00
        })
        
        # Load prefilled stones if query param is set
        stones_param = request.GET.get('stones', '')
        prefilled_stones = []
        if stones_param:
            stock_ids = [s.strip() for s in stones_param.split(',') if s.strip()]
            prefilled_stones = list(Diamond.objects.filter(stock_id__in=stock_ids))
            
        return render(request, 'transactions/memo_form.html', {
            'form': form,
            'prefilled_stones': prefilled_stones
        })
    return render(request, 'transactions/memo_form.html', {'form': form})


# API to fetch available diamonds for typeahead autocomplete
@login_required
def available_diamonds_api(request):
    q = request.GET.get('q', '').strip()
    if not q:
        return JsonResponse({'diamonds': []})
        
    diamonds = Diamond.objects.filter(
        Q(stock_id__icontains=q)
    ).values('id', 'stock_id', 'shape', 'ct', 'price_per_rate', 'sale_amt', 'color', 'clarity', 'lab', 'cert_number')[:20]
    return JsonResponse({'diamonds': list(diamonds)})


# PDF Preview view
@login_required
def memo_pdf_preview(request, memo_id):
    memo = get_object_or_404(Memo, memo_id=memo_id)
    contact = memo.contact
    
    # Construct data dict matching the template formats exactly
    data = {
        'memo': {
            'memo_no': memo.memo_id,
            'memo_date': memo.date_issued.strftime('%Y-%m-%d'),
        },
        'customer': {
            'bill_to': {
                'name': contact.name,
                'address': contact.address,
                'address_2': '',
                'city': contact.city,
                'state': '',
                'zip_code': '',
                'phone': contact.phone,
                'email': contact.email,
            },
            'ship_to': {
                'name': contact.name,
                'address': contact.address,
                'address_2': '',
                'city': contact.city,
                'state': '',
                'zip_code': '',
                'phone': contact.phone,
                'email': contact.email,
            }
        },
        'discount': {
            'value': float(memo.discount_value),
            'type': memo.discount_type,
        },
        'summary': {
            'gross_total': float(memo.gross_total),
            'grand_total': float(memo.gross_total),
            'net_total': float(memo.net_total),
        },
        'stones': []
    }
    
    for idx, item in enumerate(memo.items.all().order_by('id')):
        data['stones'].append({
            'stock_no': item.diamond.stock_id or f"Loose-{item.diamond.id}",
            'description': item.description or f"{item.diamond.shape or ''} {item.diamond.color or ''}/{item.diamond.clarity or ''}",
            'weight': float(item.weight) if item.weight is not None else (float(item.diamond.ct) if item.diamond.ct else 0.0),
            'sale_rate': float(item.rate) if item.rate is not None else (float(item.diamond.price_per_rate) if item.diamond.price_per_rate else 0.0),
            'sale_amount': float(item.amount) if item.amount is not None else (float(item.diamond.sale_amt) if item.diamond.sale_amt else 0.0),
            'remarks': item.remarks or ''
        })
        
    import base64
    import os
    from django.conf import settings

    def get_base64_image(filename):
        path = os.path.join(settings.BASE_DIR, 'static', 'images', filename)
        try:
            with open(path, 'rb') as f:
                return f"data:image/png;base64,{base64.b64encode(f.read()).decode('utf-8')}"
        except Exception:
            return ""

    context = {
        'memo': memo,
        'data': data,
        'logo_url_diamdash': get_base64_image('diamdash_logo.png'),
        'logo_url_rajat': get_base64_image('rajat_logo.png'),
    }
    return render(request, 'transactions/memo_pdf_preview.html', context)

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
        stones_param = request.GET.get('stones', '')
        
        initial_data = {
            'invoice_type': invoice_type, 
            'date_issued': timezone.now().date(), 
            'due_date': timezone.now().date() + timezone.timedelta(days=30)
        }
        
        if stones_param:
            stock_ids = [s.strip() for s in stones_param.split(',') if s.strip()]
            initial_data['stone_ids'] = ', '.join(stock_ids)
            
            # Auto-calculate sum of sale amounts
            total_sum = Diamond.objects.filter(stock_id__in=stock_ids).aggregate(total=Sum('sale_amt'))['total']
            if total_sum:
                initial_data['total_amount'] = float(total_sum)
                
        form = InvoiceForm(initial=initial_data)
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

