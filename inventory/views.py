from django.shortcuts import render, redirect, get_object_or_404
from django.views import View
from django.views.generic import ListView, CreateView
from django.urls import reverse_lazy
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.contrib.auth.mixins import LoginRequiredMixin
from decimal import Decimal
import json

from .models import Diamond
from .forms import DiamondForm

class DiamondListView(LoginRequiredMixin, ListView):
    model = Diamond
    template_name = 'inventory/list.html'
    context_object_name = 'diamonds'
    paginate_by = 50

    def get_queryset(self):
        queryset = super().get_queryset()

        # Search Query
        search_query = self.request.GET.get('search', '').strip()
        if search_query:
            queryset = queryset.filter(
                Q(stock_id__icontains=search_query) |
                Q(cert_number__icontains=search_query) |
                Q(vendor_stock_id__icontains=search_query)
            )

        # Shape Filter
        shape = self.request.GET.get('shape', '')
        if shape:
            queryset = queryset.filter(shape__iexact=shape)

        # Carat Range
        carat_min = self.request.GET.get('carat_min', '')
        carat_max = self.request.GET.get('carat_max', '')
        if carat_min:
            try:
                queryset = queryset.filter(ct__gte=float(carat_min))
            except ValueError:
                pass
        if carat_max:
            try:
                queryset = queryset.filter(ct__lte=float(carat_max))
            except ValueError:
                pass

        # Color Filter
        color = self.request.GET.get('color', '')
        if color:
            queryset = queryset.filter(color__iexact=color)

        # Clarity Filter
        clarity = self.request.GET.get('clarity', '')
        if clarity:
            queryset = queryset.filter(clarity__iexact=clarity)

        # Availability Filter
        availability = self.request.GET.get('availability', '')
        if availability:
            queryset = queryset.filter(status__iexact=availability)

        return queryset.order_by('-id')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # print("context",context)

        # Standard options for filters
        context['shapes'] = ['Round', 'Oval', 'Pear', 'Emerald', 'Cushion', 'Marquise', 'Princess', 'Radiant', 'Heart', 'Asscher']
        context['colors'] = ['D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M']
        context['clarities'] = ['FL', 'IF', 'VVS1', 'VVS2', 'VS1', 'VS2', 'SI1', 'SI2', 'I1']
        context['availabilities'] = ['Available', 'On Memo', 'Sold']

        # Filters state
        context['search_query'] = self.request.GET.get('search', '').strip()
        context['selected_shape'] = self.request.GET.get('shape', '')
        context['selected_color'] = self.request.GET.get('color', '')
        context['selected_clarity'] = self.request.GET.get('clarity', '')
        context['selected_availability'] = self.request.GET.get('availability', '')
        context['carat_min'] = self.request.GET.get('carat_min', '')
        context['carat_max'] = self.request.GET.get('carat_max', '')

        return context

    def render_to_response(self, context, **response_kwargs):
        # AJAX support for infinite scroll
        if self.request.GET.get('ajax') == '1':
            return self.response_class(
                request=self.request,
                template='inventory/table_rows.html',
                context=context,
                using=self.template_engine,
                **response_kwargs
            )
        return super().render_to_response(context, **response_kwargs)

class DiamondCreateView(LoginRequiredMixin, CreateView):
    model = Diamond
    form_class = DiamondForm
    template_name = 'inventory/diamond_form.html'
    success_url = reverse_lazy('inventory:list')

@method_decorator(csrf_exempt, name='dispatch')
class UpdatePriceView(LoginRequiredMixin, View):
    def post(self, request, *args, **kwargs):
        try:
            data = json.loads(request.body)
            diamond_id = data.get('id')
            new_price = data.get('price')

            diamond = get_object_or_404(Diamond, id=diamond_id)

            # Update price per rate
            price_val = Decimal(str(new_price))
            diamond.price_per_rate = price_val

            # Update sale amount: sale_amt = price_per_rate * ct
            if diamond.ct:
                diamond.sale_amt = price_val * diamond.ct
            else:
                diamond.sale_amt = Decimal('0.00')

            diamond.save()

            return JsonResponse({
                'success': True,
                'price_per_rate': str(diamond.price_per_rate),
                'sale_amt': str(diamond.sale_amt)
            })
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)}, status=400)
