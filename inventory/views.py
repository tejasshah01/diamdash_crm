from django.shortcuts import render, redirect, get_object_or_404
from django.views import View
from django.views.generic import ListView, CreateView
from django.urls import reverse_lazy
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.contrib.auth.mixins import LoginRequiredMixin
from django.conf import settings as django_settings
from decimal import Decimal
import json
import uuid
import os
from datetime import datetime

from .models import Diamond
from .forms import DiamondForm


def upload_file_to_s3(file_obj, folder='uploads'):
    """Upload a file to AWS S3 and return the public URL."""
    import boto3
    from botocore.exceptions import ClientError

    s3_client = boto3.client(
        's3',
        aws_access_key_id=django_settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=django_settings.AWS_SECRET_ACCESS_KEY,
        region_name=django_settings.AWS_S3_REGION_NAME,
    )

    # Generate a unique filename
    ext = os.path.splitext(file_obj.name)[1].lower()
    unique_name = f"{folder}/{uuid.uuid4().hex}_{datetime.now().strftime('%Y%m%d%H%M%S')}{ext}"

    bucket = django_settings.AWS_STORAGE_BUCKET_NAME
    try:
        s3_client.upload_fileobj(
            file_obj,
            bucket,
            unique_name,
            ExtraArgs={
                'ContentType': file_obj.content_type,
            }
        )
        # Construct the URL
        url = f"https://{bucket}.s3.{django_settings.AWS_S3_REGION_NAME}.amazonaws.com/{unique_name}"
        return url
    except ClientError as e:
        raise Exception(f"S3 upload failed: {e}")


class DiamondCreateView(LoginRequiredMixin, CreateView):
    model = Diamond
    form_class = DiamondForm
    template_name = 'inventory/diamond_form.html'
    success_url = reverse_lazy('inventory:list')

    def get_initial(self):
        initial = super().get_initial()
        stock_id = self.request.GET.get('stock_id')
        status = self.request.GET.get('status')
        if stock_id:
            initial['stock_id'] = stock_id
        if status:
            initial['status'] = status
        return initial

    def form_valid(self, form):
        diamond = form.save(commit=False)

        # Handle image file upload to S3
        image_file = form.cleaned_data.get('image_file')
        if image_file:
            try:
                image_url = upload_file_to_s3(image_file, folder='diamonds/images')
                diamond.image_link = image_url
            except Exception as e:
                form.add_error(None, f"Image upload failed: {e}")
                return self.form_invalid(form)

        # Handle certificate file upload to S3
        certificate_file = form.cleaned_data.get('certificate_file')
        if certificate_file:
            try:
                cert_url = upload_file_to_s3(certificate_file, folder='diamonds/certificates')
                diamond.certfile_link = cert_url
            except Exception as e:
                form.add_error(None, f"Certificate upload failed: {e}")
                return self.form_invalid(form)

        diamond.save()
        
        # Check next parameter
        next_param = self.request.GET.get('next') or self.request.POST.get('next')
        if next_param == 'close':
            from django.http import HttpResponse
            return HttpResponse(f"""
                <html>
                <body style="font-family: sans-serif; text-align: center; padding: 40px; background: #f4f6f9;">
                    <div style="background: white; padding: 30px; border-radius: 8px; display: inline-block; box-shadow: 0 4px 12px rgba(0,0,0,0.1);">
                        <h2 style="color: #2e7d32; margin-top: 0;">Stone Created Successfully!</h2>
                        <p>Stock ID: <strong>{diamond.stock_id}</strong></p>
                        <p>This window will close automatically...</p>
                    </div>
                    <script>
                        if (window.opener) {{
                            window.opener.postMessage({{
                                type: 'diamond_created',
                                stock_id: '{diamond.stock_id}',
                                shape: '{diamond.shape or ""}',
                                ct: '{diamond.ct or ""}',
                                price_per_rate: '{diamond.price_per_rate or ""}',
                                sale_amt: '{diamond.sale_amt or ""}',
                                color: '{diamond.color or ""}',
                                clarity: '{diamond.clarity or ""}',
                                lab: '{diamond.lab or ""}',
                                cert_number: '{diamond.cert_number or ""}'
                            }}, '*');
                            setTimeout(function() {{ window.close(); }}, 1000);
                        }} else {{
                            window.location.href = "{self.success_url}";
                        }}
                    </script>
                </body>
                </html>
            """)
        return redirect(self.success_url)


SHAPE_MAPPING = {
    'Round': ['Round', 'RBC', 'Round Brilliant', 'R.B.C.', 'ROUND BRILLIANT'],
    'Oval': ['Oval', 'MOVAL', 'MOVAL_BRILLIANT', 'MOVAL BRILLIANT', 'STEP OVAL'],
    'Pear': ['Pear', 'PEAR BRILLIANT', 'PEAR_BRILLIANT', 'PEAR'],
    'Emerald': ['Emerald', 'EMERALD CUT', 'EP.'],
    'Cushion': ['Cushion', 'Square Cushion', 'Square_cusion', 'Long Cushion', 'CUSHION MODIFIED BRILLIANT', 'CUSHION_MODIFIED_BRILLIANT', 'Long Cushion', 'Long_cusion', 'Square_cusion'],
    'Long Cushion': ['Long Cushion', 'Long_cusion', 'Long cusion', 'OLD EUROPEAN LONG CUSHION 2'],
    'Square Cushion': ['Square Cushion', 'Square_cusion', 'Square cusion', 'CUSHION MODIFIED BRILLIANT', 'CUSHION_MODIFIED_BRILLIANT', 'SQUARE CUSHION CUT', 'SQUARE CUSHION MODIFIED BRILLIANT', 'CUSHION MIXED CUT', 'SCC'],
    'Radiant': ['Radiant', 'RADIANT CUT'],
    'Princess': ['Princess', 'PRINCESS CUT'],
    'Marquise': ['Marquise', 'MQRQUISE', 'MARQUISE BRILLIANT'],
    'Asscher': ['Asscher', 'ASSCHER CUT'],
    'Heart': ['Heart', 'HEART BRILLIANT'],
    'Trilliant': ['Trilliant', 'Trillion', 'Triangular'],
    'Triangular': ['Triangular', 'Triangular Brilliant'],
    'Trillion': ['Trillion', 'Trilliant', 'TRILLIANT'],
    'Baguette': ['Baguette'],
    'Trapezoid': ['Trapezoid', 'TRAPEZE'],
    'European Cut': ['European Cut', 'European_cut'],
    'Half Moon': ['Half Moon', 'Half_Moon'],
    'Hexagonal': ['hexagonal', 'Hexagonal'],
    'Kite': ['kite', 'Kite'],
    'Octagonal': ['Octagonal', 'octagonal'],
    'Old Miner': ['Old Miner', 'Olde_Miner', 'Olde Miner'],
    'Pentagonal': ['pentagonal', 'Pentagonal'],
    'Rose': ['Rose', 'rose'],
    'Square Emerald': ['Square Emerald', 'Square_Emerald', 'Square_emerald'],
    'Square Radiant': ['Square Radiant', 'Square_Radiant', 'Square_radiant'],
    'Star': ['star', 'Star'],
    'Tapered Baguette': ['Tapered Baguette', 'Tapered_Baguette', 'Tapered_baguette'],
}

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

        # Shape Filter (Multi-select support with Synonyms)
        selected_shapes = self.request.GET.getlist('shape')
        if selected_shapes:
            shape_queries = Q()
            flat_targets = []
            
            for shape in selected_shapes:
                if shape != 'Other' and shape in SHAPE_MAPPING:
                    flat_targets.extend(SHAPE_MAPPING[shape])
                    
            if flat_targets:
                # Add both lower, upper, and exact case checks to be robust
                shape_queries |= (
                    Q(shape__in=flat_targets) | 
                    Q(shape__in=[t.lower() for t in flat_targets]) | 
                    Q(shape__in=[t.upper() for t in flat_targets])
                )
                
            if 'Other' in selected_shapes:
                # Gather all mapped values to exclude them
                all_mapped = []
                for val_list in SHAPE_MAPPING.values():
                    all_mapped.extend(val_list)
                shape_queries |= (
                    ~Q(shape__in=all_mapped) & 
                    ~Q(shape__in=[t.lower() for t in all_mapped]) & 
                    ~Q(shape__in=[t.upper() for t in all_mapped])
                )
                
            queryset = queryset.filter(shape_queries)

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

        # Color Filter (Multi-select support with W-Z and Fancy groups)
        selected_colors = self.request.GET.getlist('color')
        if selected_colors and 'ALL' not in selected_colors:
            color_queries = Q()
            standard_letters = []
            
            for color in selected_colors:
                if color == 'W-Z':
                    standard_letters.extend(['W', 'X', 'Y', 'Z', 'w', 'x', 'y', 'z'])
                elif color == 'Fancy':
                    # Fancy is handled below separately
                    pass
                else:
                    standard_letters.extend([color, color.lower(), color.upper()])
                    
            if standard_letters:
                color_queries |= Q(color__in=standard_letters)
                
            if 'Fancy' in selected_colors:
                # Filter out standard single-letter colors D-V (and W-Z handled above)
                non_fancy = ['D','E','F','G','H','I','J','K','L','M','N','O','P','Q','R','S','T','U','V','W','X','Y','Z']
                non_fancy_lower = [x.lower() for x in non_fancy]
                color_queries |= ~Q(color__in=non_fancy + non_fancy_lower) & Q(color__isnull=False) & ~Q(color="")
                
            queryset = queryset.filter(color_queries)

        # Clarity Filter (Multi-select support)
        selected_clarities = self.request.GET.getlist('clarity')
        if selected_clarities and 'ALL' not in selected_clarities:
            clarities_list = []
            for c in selected_clarities:
                clarities_list.extend([c, c.lower(), c.upper()])
            queryset = queryset.filter(clarity__in=clarities_list)

        # Lab Filter (Multi-select support)
        selected_labs = self.request.GET.getlist('lab')
        if selected_labs and 'ALL' not in selected_labs:
            lab_queries = Q()
            flat_labs = []
            for l in selected_labs:
                if l == 'NO-CERT':
                    # None, NULL, empty string, or 'NO-CERT'
                    lab_queries |= Q(lab__isnull=True) | Q(lab="") | Q(lab__iexact='None') | Q(lab__iexact='NO-CERT')
                else:
                    flat_labs.extend([l, l.lower(), l.upper()])
            if flat_labs:
                lab_queries |= Q(lab__in=flat_labs)
            queryset = queryset.filter(lab_queries)

        # Availability Filter
        availability = self.request.GET.get('availability', '')
        if availability:
            queryset = queryset.filter(status__iexact=availability)

        return queryset.order_by('-id')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Standard options for filters (cased nicely)
        context['shapes'] = [
            'Round', 'Oval', 'Pear', 'Emerald', 'Princess', 'Radiant', 
            'Marquise', 'Asscher', 'Heart', 'Triangular', 'Trillion', 'Baguette', 
            'Trapezoid', 'European Cut', 'Half Moon', 'Hexagonal', 
            'Kite', 'Long Cushion', 'Octagonal', 'Old Miner', 
            'Pentagonal', 'Rose', 'Square Cushion', 'Square Emerald', 
            'Square Radiant', 'Star', 'Tapered Baguette', 'Other'
        ]
        context['colors'] = ['D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O', 'P', 'Q', 'R', 'S', 'T', 'U', 'V', 'W-Z', 'Fancy']
        context['clarities'] = ['FL', 'IF', 'VVS1', 'VVS2', 'VS1', 'VS2', 'SI1', 'SI2', 'I1', 'I2', 'I3']
        context['labs'] = ['IGI', 'GIA', 'HRD', 'GCAL', 'NO-CERT', 'AGS']
        context['availabilities'] = ['Available', 'On Memo', 'Sold']

        # Filters state for matching selected button classes
        context['search_query'] = self.request.GET.get('search', '').strip()
        context['selected_shapes'] = self.request.GET.getlist('shape')
        context['selected_colors'] = self.request.GET.getlist('color')
        context['selected_clarities'] = self.request.GET.getlist('clarity')
        context['selected_labs'] = self.request.GET.getlist('lab')
        context['selected_availability'] = self.request.GET.get('availability', '')
        context['carat_min'] = self.request.GET.get('carat_min', '')
        context['carat_max'] = self.request.GET.get('carat_max', '')

        # Determine if any active filters are applied (excluding defaults)
        has_active_filters = bool(
            context['search_query'] or
            any(s for s in context['selected_shapes'] if s and s != 'ALL') or
            any(c for c in context['selected_colors'] if c and c != 'ALL') or
            any(cl for cl in context['selected_clarities'] if cl and cl != 'ALL') or
            any(l for l in context['selected_labs'] if l and l != 'ALL') or
            context['selected_availability'] or
            context['carat_min'] or
            context['carat_max']
        )
        context['has_active_filters'] = has_active_filters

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
