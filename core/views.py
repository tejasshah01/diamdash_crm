from django.shortcuts import render, redirect
from django.db.models import Sum
from django.utils import timezone
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from inventory.models import Diamond
from contacts.models import Contact
from transactions.models import Memo, Invoice

@login_required
def dashboard(request):
    # Calculate total stock value from Supabase diamonds table (buyamt for Available stones)
    total_val = Diamond.objects.filter(status__iexact='Available').aggregate(Sum('buyamt'))['buyamt__sum'] or 0
    total_stock_value = f"${total_val:,.2f}" if total_val else "$0.00"

    # Count active memos (those that have at least one stone with status 'Pending')
    active_memos = Memo.objects.filter(items__status='Pending').distinct().count()

    # Calculate sales for this month (Sales Invoices)
    now = timezone.now()
    sales_val = Invoice.objects.filter(
        invoice_type='Sales', 
        date_issued__year=now.year, 
        date_issued__month=now.month
    ).aggregate(Sum('total_amount'))['total_amount__sum'] or 0
    total_sales_month = f"${sales_val:,.2f}" if sales_val else "$0.00"

    # Count active contacts
    active_contacts_count = Contact.objects.filter(status='Active').count()
    customers_count = Contact.objects.filter(contact_type='Customer', status='Active').count()
    vendors_count = Contact.objects.filter(contact_type='Vendor', status='Active').count()

    # Recent memo transactions
    recent_memos_list = []
    db_memos = Memo.objects.order_by('-created_at')[:5]
    for memo in db_memos:
        total_weight = 0
        total_value = 0
        diamonds_count = memo.items.count()
        for item in memo.items.all():
            if item.diamond.ct:
                total_weight += item.diamond.ct
            if item.diamond.sale_amt:
                total_value += item.diamond.sale_amt
                
        recent_memos_list.append({
            'id': memo.memo_id,
            'broker': memo.contact.name,
            'diamonds_count': diamonds_count,
            'weight': f"{total_weight:.2f} ct",
            'value': f"${total_value:,.2f}",
            'date': memo.date_issued.strftime('%Y-%m-%d'),
            'status': 'Pending' if memo.items.filter(status='Pending').exists() else 'Resolved'
        })

    # Recent inventory stock from Supabase (last 5 added diamonds)
    db_stock = Diamond.objects.order_by('-id')[:5]
    recent_stock_list = []
    for stone in db_stock:
        recent_stock_list.append({
            'stock_id': stone.stock_id or f"ID-{stone.id}",
            'shape': stone.shape or 'Round',
            'weight': f"{stone.ct:.2f} ct" if stone.ct else "N/A",
            'color': stone.color or 'N/A',
            'clarity': stone.clarity or 'N/A',
            'cut': stone.cut or 'N/A',
            'lab': stone.lab or 'None',
            'price': f"${stone.sale_amt:,.2f}" if stone.sale_amt else "$0.00",
            'status': stone.status or 'Available'
        })

    context = {
        'total_stock_value': total_stock_value,
        'active_memos': active_memos,
        'total_sales_month': total_sales_month,
        'active_customers': active_contacts_count,
        'customers_count': customers_count,
        'vendors_count': vendors_count,
        'recent_memos': recent_memos_list,
        'recent_stock': recent_stock_list,
    }
    return render(request, 'core/dashboard.html', context)


def logout_view(request):
    logout(request)
    return redirect('core:login')


