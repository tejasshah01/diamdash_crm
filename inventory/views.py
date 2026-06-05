from django.shortcuts import render, redirect
from django.core.paginator import Paginator
from django.db.models import Q
from .models import Diamond
from .forms import DiamondForm

def inventory_list(request):
    diamonds = Diamond.objects.all()

    # Search Query
    search_query = request.GET.get('search', '').strip()
    if search_query:
        diamonds = diamonds.filter(
            Q(stock_id__icontains=search_query) |
            Q(cert_number__icontains=search_query) |
            Q(vendor_stock_id__icontains=search_query)
        )

    # Shape Filter
    shape = request.GET.get('shape', '')
    if shape:
        diamonds = diamonds.filter(shape__iexact=shape)

    # Carat Range
    carat_min = request.GET.get('carat_min', '')
    carat_max = request.GET.get('carat_max', '')
    if carat_min:
        try:
            diamonds = diamonds.filter(ct__gte=float(carat_min))
        except ValueError:
            pass
    if carat_max:
        try:
            diamonds = diamonds.filter(ct__lte=float(carat_max))
        except ValueError:
            pass

    # Color Filter
    color = request.GET.get('color', '')
    if color:
        diamonds = diamonds.filter(color__iexact=color)

    # Clarity Filter
    clarity = request.GET.get('clarity', '')
    if clarity:
        diamonds = diamonds.filter(clarity__iexact=clarity)

    # Availability Filter
    availability = request.GET.get('availability', '')
    if availability:
        diamonds = diamonds.filter(status__iexact=availability)
    else:
        # Default behavior: show everything, but order it nicely
        pass

    diamonds = diamonds.order_by('-id')

    # Pagination: 50 items per page
    paginator = Paginator(diamonds, 50)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Standard options for filters
    shapes = ['Round', 'Oval', 'Pear', 'Emerald', 'Cushion', 'Marquise', 'Princess', 'Radiant', 'Heart', 'Asscher']
    colors = ['D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M']
    clarities = ['FL', 'IF', 'VVS1', 'VVS2', 'VS1', 'VS2', 'SI1', 'SI2', 'I1']
    availabilities = ['Available', 'On Memo', 'Sold']

    context = {
        'page_obj': page_obj,
        'shapes': shapes,
        'colors': colors,
        'clarities': clarities,
        'availabilities': availabilities,
        'search_query': search_query,
        'selected_shape': shape,
        'selected_color': color,
        'selected_clarity': clarity,
        'selected_availability': availability,
        'carat_min': carat_min,
        'carat_max': carat_max,
    }
    return render(request, 'inventory/list.html', context)

def diamond_create(request):
    if request.method == 'POST':
        form = DiamondForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('inventory:list')
    else:
        form = DiamondForm()
    return render(request, 'inventory/diamond_form.html', {'form': form})

