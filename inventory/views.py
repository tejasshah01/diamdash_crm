from django.shortcuts import render, redirect, get_object_or_404
from django.views import View
from django.views.generic import ListView, CreateView
from django.urls import reverse_lazy
from django.db.models import Q
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.contrib.auth.mixins import LoginRequiredMixin
from django.conf import settings as django_settings
from decimal import Decimal
import json
import uuid
import os
import io
from datetime import datetime
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

from .models import Diamond
from .forms import DiamondForm
from contacts.models import Contact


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
        print('initial', initial)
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


class DiamondEditView(LoginRequiredMixin, View):
    """Edit an existing diamond using the same form as create."""
    def get(self, request, pk):
        diamond = get_object_or_404(Diamond, pk=pk)
        form = DiamondForm(instance=diamond)
        return render(request, 'inventory/diamond_form.html', {
            'form': form,
            'is_edit': True,
            'diamond': diamond,
        })

    def post(self, request, pk):
        diamond = get_object_or_404(Diamond, pk=pk)
        form = DiamondForm(request.POST, request.FILES, instance=diamond)
        if form.is_valid():
            diamond = form.save(commit=False)

            # Handle image file upload to S3
            image_file = form.cleaned_data.get('image_file')
            if image_file:
                try:
                    image_url = upload_file_to_s3(image_file, folder='diamonds/images')
                    diamond.image_link = image_url
                except Exception as e:
                    form.add_error(None, f"Image upload failed: {e}")
                    return render(request, 'inventory/diamond_form.html', {
                        'form': form, 'is_edit': True, 'diamond': diamond,
                    })

            # Handle certificate file upload to S3
            certificate_file = form.cleaned_data.get('certificate_file')
            if certificate_file:
                try:
                    cert_url = upload_file_to_s3(certificate_file, folder='diamonds/certificates')
                    diamond.certfile_link = cert_url
                except Exception as e:
                    form.add_error(None, f"Certificate upload failed: {e}")
                    return render(request, 'inventory/diamond_form.html', {
                        'form': form, 'is_edit': True, 'diamond': diamond,
                    })

            diamond.save()
            return redirect('inventory:list')
        return render(request, 'inventory/diamond_form.html', {
            'form': form, 'is_edit': True, 'diamond': diamond,
        })


@method_decorator(csrf_exempt, name='dispatch')
class DiamondDeleteView(LoginRequiredMixin, View):
    """Delete a diamond via AJAX POST and return JSON response."""
    def post(self, request, pk):
        try:
            diamond = get_object_or_404(Diamond, pk=pk)
            stock_id = diamond.stock_id or str(diamond.id)
            diamond.delete()
            return JsonResponse({'success': True, 'message': f'Diamond {stock_id} deleted successfully.'})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)}, status=400)


SHAPE_MAPPING = {
    'Round': ['Round', 'RBC', 'Round Brilliant', 'R.B.C.', 'ROUND BRILLIANT'],
    'Oval': ['Oval', 'MOVAL', 'MOVAL_BRILLIANT', 'MOVAL BRILLIANT', 'STEP OVAL'],
    'Pear': ['Pear', 'PEAR BRILLIANT', 'PEAR_BRILLIANT', 'PEAR', 'Pear Modified Brilliant', 'Pear Modified', 'PEAR MODIFIED BRILLIANT', 'PEAR MODIFIED'],
    'Emerald': ['Emerald', 'EMERALD CUT', 'EP.'],
    'Cushion': ['Cushion', 'Square Cushion', 'Square_cusion', 'Long Cushion', 'CUSHION MODIFIED BRILLIANT', 'CUSHION_MODIFIED_BRILLIANT', 'Long Cushion', 'Long_cusion', 'Square_cusion', 'Cushion Modified Brilliant', 'Cushion Modified'],
    'Long Cushion': ['Long Cushion', 'Long_cusion', 'Long cusion', 'OLD EUROPEAN LONG CUSHION 2'],
    'Square Cushion': ['Square Cushion', 'Square_cusion', 'Square cusion', 'CUSHION MODIFIED BRILLIANT', 'CUSHION_MODIFIED_BRILLIANT', 'SQUARE CUSHION CUT', 'SQUARE CUSHION MODIFIED BRILLIANT', 'CUSHION MIXED CUT', 'SCC'],
    'Radiant': ['Radiant', 'RADIANT CUT'],
    'Princess': ['Princess', 'PRINCESS CUT', 'Princess Modified Cut', 'Princess Modified', 'Square Princess', 'PRINCESS MODIFIED CUT'],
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

def apply_diamond_filters(request, queryset):
    """Apply all search and filter parameters from the request to the given queryset.
    This is extracted so that both DiamondListView and ExportExcelView can reuse it."""

    # Search Query
    search_query = request.GET.get('search', '').strip()
    if search_query:
        queryset = queryset.filter(
            Q(stock_id__icontains=search_query) |
            Q(cert_number__icontains=search_query) |
            Q(vendor_stock_id__icontains=search_query)
        )

    # Shape Filter (Multi-select support with Synonyms)
    selected_shapes = request.GET.getlist('shape')
    if selected_shapes:
        shape_queries = Q()
        flat_targets = []
        
        for shape in selected_shapes:
            if shape != 'Other' and shape in SHAPE_MAPPING:
                flat_targets.extend(SHAPE_MAPPING[shape])
            else:
                flat_targets.append(shape)
                
        if flat_targets:
            target_queries = Q()
            for target in flat_targets:
                target_queries |= Q(shape__iexact=target)
            shape_queries |= target_queries
            
        if 'Other' in selected_shapes:
            all_mapped = []
            for val_list in SHAPE_MAPPING.values():
                all_mapped.extend(val_list)
            
            other_queries = Q()
            for val in all_mapped:
                other_queries &= ~Q(shape__iexact=val)
            shape_queries |= other_queries
            
        queryset = queryset.filter(shape_queries)

    # Carat Range
    carat_min = request.GET.get('carat_min', '')
    carat_max = request.GET.get('carat_max', '')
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
    selected_colors = request.GET.getlist('color')
    if selected_colors and 'ALL' not in selected_colors:
        color_queries = Q()
        standard_letters = []
        
        for color in selected_colors:
            if color == 'W-Z':
                standard_letters.extend(['W', 'X', 'Y', 'Z', 'w', 'x', 'y', 'z'])
            elif color == 'Fancy':
                pass
            else:
                standard_letters.extend([color, color.lower(), color.upper()])
                
        if standard_letters:
            color_queries |= Q(color__in=standard_letters)
            
        if 'Fancy' in selected_colors:
            non_fancy = ['D','E','F','G','H','I','J','K','L','M','N','O','P','Q','R','S','T','U','V','W','X','Y','Z']
            non_fancy_lower = [x.lower() for x in non_fancy]
            color_queries |= ~Q(color__in=non_fancy + non_fancy_lower) & Q(color__isnull=False) & ~Q(color="")
            
        queryset = queryset.filter(color_queries)

    # Clarity Filter (Multi-select support)
    selected_clarities = request.GET.getlist('clarity')
    if selected_clarities and 'ALL' not in selected_clarities:
        clarities_list = []
        for c in selected_clarities:
            clarities_list.extend([c, c.lower(), c.upper()])
        queryset = queryset.filter(clarity__in=clarities_list)

    # Lab Filter (Multi-select support)
    selected_labs = request.GET.getlist('lab')
    if selected_labs and 'ALL' not in selected_labs:
        lab_queries = Q()
        flat_labs = []
        for l in selected_labs:
            if l == 'NO-CERT':
                lab_queries |= Q(lab__isnull=True) | Q(lab="") | Q(lab__iexact='None') | Q(lab__iexact='NO-CERT')
            else:
                flat_labs.extend([l, l.lower(), l.upper()])
        if flat_labs:
            lab_queries |= Q(lab__in=flat_labs)
        queryset = queryset.filter(lab_queries)

    # Availability Filter
    availability = request.GET.get('availability', '')
    if availability:
        queryset = queryset.filter(status__iexact=availability)

    # Cut Filter (Multi-select support with Synonyms)
    selected_cuts = request.GET.getlist('cut')
    if selected_cuts and 'ALL' not in selected_cuts:
        cut_mapping = {
            'ID': ['ID', 'Ideal', 'ideal'],
            'EX': ['EX', 'Excellent', 'excellent', 'E'],
            'VG': ['VG', 'Very Good', 'very good', 'Very_Good'],
            'GD': ['GD', 'Good', 'good', 'G'],
            'FR': ['FR', 'Fair', 'fair', 'F']
        }
        cut_targets = []
        for cut in selected_cuts:
            if cut in cut_mapping:
                cut_targets.extend(cut_mapping[cut])
            else:
                cut_targets.extend([cut, cut.lower(), cut.upper()])
        queryset = queryset.filter(cut__in=cut_targets)

    # Polish Filter (Multi-select support with Synonyms)
    selected_polishes = request.GET.getlist('polish')
    if selected_polishes and 'ALL' not in selected_polishes:
        polish_mapping = {
            'EX': ['EX', 'Excellent', 'excellent', 'E'],
            'VG': ['VG', 'Very Good', 'very good', 'Very_Good'],
            'GD': ['GD', 'Good', 'good', 'G'],
            'FR': ['FR', 'Fair', 'fair', 'F']
        }
        polish_targets = []
        for polish in selected_polishes:
            if polish in polish_mapping:
                polish_targets.extend(polish_mapping[polish])
            else:
                polish_targets.extend([polish, polish.lower(), polish.upper()])
        queryset = queryset.filter(polish__in=polish_targets)

    # Symmetry Filter (Multi-select support with Synonyms)
    selected_symmetries = request.GET.getlist('symm')
    if selected_symmetries and 'ALL' not in selected_symmetries:
        symm_mapping = {
            'EX': ['EX', 'Excellent', 'excellent', 'E'],
            'VG': ['VG', 'Very Good', 'very good', 'Very_Good'],
            'GD': ['GD', 'Good', 'good', 'G'],
            'FR': ['FR', 'Fair', 'fair', 'F']
        }
        symm_targets = []
        for symm in selected_symmetries:
            if symm in symm_mapping:
                symm_targets.extend(symm_mapping[symm])
            else:
                symm_targets.extend([symm, symm.lower(), symm.upper()])
        queryset = queryset.filter(symm__in=symm_targets)

    # Fluorescence Filter (Multi-select support with Synonyms)
    selected_fluos = request.GET.getlist('fluo')
    if selected_fluos and 'ALL' not in selected_fluos:
        fluo_mapping = {
            'NONE': ['NONE', 'None', 'none', 'NON', 'N'],
            'FNT': ['FNT', 'Faint', 'faint', 'FAINT', 'F'],
            'MED': ['MED', 'Medium', 'medium', 'MEDIUM', 'M'],
            'STG': ['STG', 'Strong', 'strong', 'STRONG', 'S'],
            'VS': ['VS', 'Very Strong', 'very strong', 'VERY STRONG', 'VStg', 'VSTRONG']
        }
        fluo_targets = []
        fluo_queries = Q()
        for fluo in selected_fluos:
            if fluo in fluo_mapping:
                fluo_targets.extend(fluo_mapping[fluo])
            else:
                fluo_targets.extend([fluo, fluo.lower(), fluo.upper()])
        if 'NONE' in selected_fluos:
            fluo_queries |= Q(fluo__isnull=True) | Q(fluo="")
        if fluo_targets:
            fluo_queries |= Q(fluo__in=fluo_targets)
        queryset = queryset.filter(fluo_queries)

    # Measurement Filters: Length Range
    length_min = request.GET.get('length_min', '')
    length_max = request.GET.get('length_max', '')
    if length_min:
        try:
            queryset = queryset.filter(length__gte=float(length_min))
        except ValueError:
            pass
    if length_max:
        try:
            queryset = queryset.filter(length__lte=float(length_max))
        except ValueError:
            pass

    # Measurement Filters: Width Range
    width_min = request.GET.get('width_min', '')
    width_max = request.GET.get('width_max', '')
    if width_min:
        try:
            queryset = queryset.filter(width__gte=float(width_min))
        except ValueError:
            pass
    if width_max:
        try:
            queryset = queryset.filter(width__lte=float(width_max))
        except ValueError:
            pass

    # Measurement Filters: Height Range
    height_min = request.GET.get('height_min', '')
    height_max = request.GET.get('height_max', '')
    if height_min:
        try:
            queryset = queryset.filter(height__gte=float(height_min))
        except ValueError:
            pass
    if height_max:
        try:
            queryset = queryset.filter(height__lte=float(height_max))
        except ValueError:
            pass

    # Depth Range
    depth_min = request.GET.get('depth_min', '')
    depth_max = request.GET.get('depth_max', '')
    if depth_min:
        try:
            queryset = queryset.filter(depth__gte=float(depth_min))
        except ValueError:
            pass
    if depth_max:
        try:
            queryset = queryset.filter(depth__lte=float(depth_max))
        except ValueError:
            pass

    # Ratio Range
    ratio_min = request.GET.get('ratio_min', '')
    ratio_max = request.GET.get('ratio_max', '')
    if ratio_min:
        try:
            queryset = queryset.filter(ratio__gte=float(ratio_min))
        except ValueError:
            pass
    if ratio_max:
        try:
            queryset = queryset.filter(ratio__lte=float(ratio_max))
        except ValueError:
            pass

    # Table Range
    table_min = request.GET.get('table_min', '')
    table_max = request.GET.get('table_max', '')
    if table_min:
        try:
            queryset = queryset.filter(table__gte=float(table_min))
        except ValueError:
            pass
    if table_max:
        try:
            queryset = queryset.filter(table__lte=float(table_max))
        except ValueError:
            pass

    # Funnel Filter: Customer and transaction-based Availability
    funnel_customer_id = request.GET.get('funnel_customer', '')
    funnel_availability = request.GET.get('funnel_availability', '')
    funnel_vendor = request.GET.get('funnel_vendor', '')

    if funnel_customer_id or funnel_availability:
        if funnel_availability == 'Available':
            queryset = queryset.filter(status__iexact='Available')
        elif funnel_availability == 'On Memo':
            if funnel_customer_id:
                queryset = queryset.filter(memo_items__memo__contact_id=funnel_customer_id, memo_items__status='Pending')


            else:
                queryset = queryset.filter(memo_items__status='Pending')
        elif funnel_availability == 'Invoice (Open invoice)':
            if funnel_customer_id:
                queryset = queryset.filter(invoices__contact_id=funnel_customer_id, invoices__status__in=['Unpaid', 'Partial'])
            else:
                queryset = queryset.filter(invoices__status__in=['Unpaid', 'Partial'])
        elif funnel_availability == 'Paid Invoice (Close Invoice)':
            if funnel_customer_id:
                queryset = queryset.filter(invoices__contact_id=funnel_customer_id, invoices__status='Paid')
            else:
                queryset = queryset.filter(invoices__status='Paid')
        else:
            if funnel_customer_id:
                queryset = queryset.filter(
                    Q(memo_items__memo__contact_id=funnel_customer_id, memo_items__status='Pending') |
                    Q(invoices__contact_id=funnel_customer_id)
                )
        queryset = queryset.distinct()

    # Funnel Filter: Vendor
    funnel_vendor = request.GET.get('funnel_vendor', '')
    if funnel_vendor:
        queryset = queryset.filter(vendor_id=funnel_vendor)

    # Dynamic Sorting
    sort_by = request.GET.get('sort_by', '')
    order = request.GET.get('order', 'asc')

    valid_sort_fields = {
        'status': 'status',
        'stock_id': 'stock_id',
        'shape': 'shape',
        'ct': 'ct',
        'color': 'color',
        'clarity': 'clarity',
        'price_per_rate': 'price_per_rate',
        'sale_amt': 'sale_amt',
        'lab': 'lab',
        'cert_number': 'cert_number',
        'cut': 'cut',
        'polish': 'polish',
        'symm': 'symm',
        'measurements': 'measurements',
        'ratio': 'ratio',
        'table': 'table',
        'depth': 'depth',
        'fluo': 'fluo',
        'fluo_color': 'fluo_color',
        'girdle_thin': 'girdle_thin',
        'girdle_thick': 'girdle_thick',
        'girdle_percent': 'girdle_percent',
        'crown_height': 'crown_height',
        'crown_angle': 'crown_angle',
        'pavilion_angle': 'pavilion_angle',
        'girdle_condition': 'girdle_condition',
        'culet_size': 'culet_size',
    }

    if sort_by in valid_sort_fields:
        db_field = valid_sort_fields[sort_by]
        if order == 'desc':
            return queryset.order_by(f'-{db_field}', '-id')
        else:
            return queryset.order_by(db_field, '-id')

    return queryset.order_by('-id')


class DiamondListView(LoginRequiredMixin, ListView):
    model = Diamond
    template_name = 'inventory/list.html'
    context_object_name = 'diamonds'
    paginate_by = 50

    def get_queryset(self):
        queryset = super().get_queryset()
        return apply_diamond_filters(self.request, queryset)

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
        context['availabilities'] = ['Available', 'On Memo', 'Sold', 'Hold']
        context['cuts'] = ['ID', 'EX', 'VG', 'GD', 'FR']
        context['polishes'] = ['EX', 'VG', 'GD', 'FR']
        context['symmetries'] = ['EX', 'VG', 'GD', 'FR']
        context['fluos'] = ['NONE', 'FNT', 'MED', 'STG', 'VS']

        # Filters state for matching selected button classes
        context['search_query'] = self.request.GET.get('search', '').strip()
        context['selected_shapes'] = self.request.GET.getlist('shape')
        context['selected_colors'] = self.request.GET.getlist('color')
        context['selected_clarities'] = self.request.GET.getlist('clarity')
        context['selected_labs'] = self.request.GET.getlist('lab')
        context['selected_cuts'] = self.request.GET.getlist('cut')
        context['selected_polishes'] = self.request.GET.getlist('polish')
        context['selected_symmetries'] = self.request.GET.getlist('symm')
        context['selected_fluos'] = self.request.GET.getlist('fluo')
        context['selected_availability'] = self.request.GET.get('availability', '')
        context['carat_min'] = self.request.GET.get('carat_min', '')
        context['carat_max'] = self.request.GET.get('carat_max', '')
        context['length_min'] = self.request.GET.get('length_min', '')
        context['length_max'] = self.request.GET.get('length_max', '')
        context['width_min'] = self.request.GET.get('width_min', '')
        context['width_max'] = self.request.GET.get('width_max', '')
        context['height_min'] = self.request.GET.get('height_min', '')
        context['height_max'] = self.request.GET.get('height_max', '')
        context['depth_min'] = self.request.GET.get('depth_min', '')
        context['depth_max'] = self.request.GET.get('depth_max', '')
        context['ratio_min'] = self.request.GET.get('ratio_min', '')
        context['ratio_max'] = self.request.GET.get('ratio_max', '')
        context['table_min'] = self.request.GET.get('table_min', '')
        context['table_max'] = self.request.GET.get('table_max', '')

        # Sorting State
        context['sort_by'] = self.request.GET.get('sort_by', '')
        context['order'] = self.request.GET.get('order', 'asc')
        context['funnel_vendors'] = Contact.objects.filter(
            contact_type='Vendor'
        ).order_by('name')

        context['funnel_vendor'] = self.request.GET.get(
            'funnel_vendor',
            ''
        )

        # Funnel Filter Options
        context['funnel_customers'] = Contact.objects.filter(contact_type='Customer').order_by('name')
        context['funnel_customer_id'] = self.request.GET.get('funnel_customer', '')
        context['funnel_availability'] = self.request.GET.get('funnel_availability', '')
        if context['funnel_customer_id']:
            try:
                funnel_customer = Contact.objects.get(id=context['funnel_customer_id'])
                context['funnel_customer_name'] = funnel_customer.name
            except Contact.DoesNotExist:
                pass

        if context['funnel_vendor']:
            try:
                vendor = Contact.objects.get(
                    code=context['funnel_vendor']
                )
                print('vendor',vendor.name)
                context['funnel_vendor_name'] = vendor.name
            except Contact.DoesNotExist:
                pass

        # Determine if any active filters are applied (excluding defaults)
        has_active_filters = bool(
            context['search_query'] or
            any(s for s in context['selected_shapes'] if s and s != 'ALL') or
            any(c for c in context['selected_colors'] if c and c != 'ALL') or
            any(cl for cl in context['selected_clarities'] if cl and cl != 'ALL') or
            any(l for l in context['selected_labs'] if l and l != 'ALL') or
            any(ct for ct in context['selected_cuts'] if ct and ct != 'ALL') or
            any(p for p in context['selected_polishes'] if p and p != 'ALL') or
            any(sy for sy in context['selected_symmetries'] if sy and sy != 'ALL') or
            any(fl for fl in context['selected_fluos'] if fl and fl != 'ALL') or
            context['selected_availability'] or
            context['carat_min'] or
            context['carat_max'] or
            context['length_min'] or
            context['length_max'] or
            context['width_min'] or
            context['width_max'] or
            context['height_min'] or
            context['height_max'] or
            context['depth_min'] or
            context['depth_max'] or
            context['ratio_min'] or
            context['ratio_max'] or
            context['table_min'] or
            context['table_max'] or
            context['funnel_customer_id'] or
            context['funnel_availability']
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


class ExportExcelView(LoginRequiredMixin, View):
    """Export diamonds to a professionally styled Excel (.xlsx) file.
    Supports three modes via ?export_type= parameter:
      - 'selected': export only the diamonds whose IDs are in ?ids=1,2,3
      - 'filtered': export all diamonds matching the current filter query params
      - 'all': export every diamond in the database
    """

    # Column definitions: (model field name, excel header label)
    EXPORT_COLUMNS = [
        ('stock_id', 'Stock ID'),
        ('vendor_stock_id', 'Vendor Stock ID'),
        ('status', 'Status'),
        ('type', 'Type'),
        ('shape', 'Shape'),
        ('ct', 'Carat'),
        ('color', 'Color'),
        ('clarity', 'Clarity'),
        ('price_per_rate', 'Price/Rate ($)'),
        ('sale_amt', 'Sale Amount ($)'),
        ('buyrate', 'Buy Rate ($)'),
        ('buyamt', 'Buy Amount ($)'),
        ('lab', 'Lab'),
        ('cert_number', 'Cert Number'),
        ('cut', 'Cut'),
        ('polish', 'Polish'),
        ('symm', 'Symmetry'),
        ('measurements', 'Measurements'),
        ('length', 'Length'),
        ('width', 'Width'),
        ('height', 'Height'),
        ('ratio', 'Ratio'),
        ('table', 'Table %'),
        ('depth', 'Depth %'),
        ('fluo', 'Fluorescence'),
        ('fluo_color', 'Fluo Color'),
        ('girdle_thin', 'Girdle Thin'),
        ('girdle_thick', 'Girdle Thick'),
        ('girdle_percent', 'Girdle %'),
        ('girdle_condition', 'Girdle Condition'),
        ('crown_height', 'Crown Height'),
        ('crown_angle', 'Crown Angle'),
        ('pavilion_angle', 'Pavilion Angle'),
        ('pavilion_depth', 'Pavilion Depth'),
        ('culet_size', 'Culet Size'),
        ('location', 'Location'),
        ('return_timeline', 'Return Timeline'),
        ('delivery_day', 'Delivery Day'),
        ('video_link', 'Video Link'),
        ('image_link', 'Image Link'),
        ('ai_image_link', 'AI Image Link'),
        ('certfile_link', 'Cert File Link'),
    ]

    def get(self, request, *args, **kwargs):
        export_type = request.GET.get('export_type', 'all')
        queryset = Diamond.objects.all()

        if export_type == 'selected':
            ids_str = request.GET.get('ids', '')
            if ids_str:
                id_list = [int(x) for x in ids_str.split(',') if x.strip().isdigit()]
                queryset = queryset.filter(id__in=id_list)
            else:
                queryset = queryset.none()
        elif export_type == 'filtered':
            queryset = apply_diamond_filters(request, queryset)

        diamonds = queryset.order_by('-id')

        # Build workbook
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'Diamond Inventory'

        # Styles
        header_font = Font(name='Calibri', bold=True, size=11, color='FFFFFF')
        header_fill = PatternFill(start_color='1B3A5C', end_color='1B3A5C', fill_type='solid')
        header_alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        thin_border = Border(
            left=Side(style='thin', color='D0D5DD'),
            right=Side(style='thin', color='D0D5DD'),
            top=Side(style='thin', color='D0D5DD'),
            bottom=Side(style='thin', color='D0D5DD'),
        )
        data_font = Font(name='Calibri', size=10)
        even_fill = PatternFill(start_color='F0F4F8', end_color='F0F4F8', fill_type='solid')
        odd_fill = PatternFill(fill_type=None)

        # Write header row
        headers = [col[1] for col in self.EXPORT_COLUMNS]
        for col_idx, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            cell.border = thin_border

        # Write data rows
        for row_idx, diamond in enumerate(diamonds, 2):
            row_fill = even_fill if row_idx % 2 == 0 else odd_fill
            for col_idx, (field_name, _) in enumerate(self.EXPORT_COLUMNS, 1):
                value = getattr(diamond, field_name, None)
                # Convert Decimal to float for Excel compatibility
                if isinstance(value, Decimal):
                    value = float(value)
                cell = ws.cell(row=row_idx, column=col_idx, value=value if value is not None else '')
                cell.font = data_font
                cell.border = thin_border
                cell.fill = row_fill
                cell.alignment = Alignment(horizontal='center', vertical='center')

        # Auto-adjust column widths
        for col_idx, (_, header) in enumerate(self.EXPORT_COLUMNS, 1):
            max_length = len(header) + 2
            for row_idx in range(2, min(ws.max_row + 1, 102)):  # sample first 100 rows
                cell_value = ws.cell(row=row_idx, column=col_idx).value
                if cell_value:
                    max_length = max(max_length, len(str(cell_value)) + 2)
            ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = min(max_length, 40)

        # Freeze top row
        ws.freeze_panes = 'A2'

        # Return binary response
        output = io.BytesIO()
        wb.save(output)
        output.seek(0)

        response = HttpResponse(
            output.read(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = 'attachment; filename="DiamDash_Inventory_Export.xlsx"'
        return response


from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt

@login_required
@require_POST
def bulk_hold_diamonds(request):
    """Bulk update selected diamonds status to 'Hold' via AJAX."""
    try:
        data = json.loads(request.body)
        ids = data.get('ids', [])
        if not ids:
            return JsonResponse({'success': False, 'error': 'No diamonds selected.'}, status=400)
        
        # Bulk update in database (db_column availability is automatically mapped)
        updated_count = Diamond.objects.filter(id__in=ids).update(status='Hold')
        return JsonResponse({'success': True, 'updated_count': updated_count})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)

