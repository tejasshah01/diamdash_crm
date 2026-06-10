import io
import csv
from decimal import Decimal, InvalidOperation
from django.db import transaction
from django.http import JsonResponse
from django.views import View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

# Import models
from inventory.models import Diamond, ShapeImage
from contacts.models import Contact

import openpyxl
from zoneinfo import ZoneInfo
from datetime import datetime, timedelta

# Shape Normalization Map
SHAPE_MAP = {
    "Round"            : ["Round", "RD", "Round Brilliant", "RND", "ROUND"],
    "Oval"             : ["Oval", "OV", "OVL", "Oval Brilliant", "Modified Oval Brilliant", "Oval Modified Brilliant"],
    "Emerald"          : ["Emerald", "EM", "EMR", "Emerald Cut"],
    "Radiant"          : ["Radiant", "RAD", "Radiant Cut", "Cut cornered rectengular modified brilliant"],
    "Pear"             : ["Pear", "PE", "PS", "Pear Shape", "Pear Modified Brilliant", "Pear Modified", "PEAR MODIFIED BRILLIANT", "PEAR MODIFIED"],
    "Princess"         : ["Princess", "PC", "PR", "Princess Cut", "Princess Modified Cut", "Square Princess", "PRINCESS MODIFIED CUT"],
    "Cushion"          : ["Cushion", "Cushion Modified Brilliant", "Cushion Modified"],
    "Square Cushion"   : ["Sq Cushion", "Square Cushion", "CU", "Cushion Brilliant", "Cushion Cut"],
    "Long Cushion"     : ["Long Cushion", "Cushion Long", "L.Cushion", "LC",
                          "Long Cusion", "L Cushion", "CU-L", "CUL", "Cushion L",
                          "Elongated Cushion", "Cush Long"],
    "Asscher"          : ["Asscher", "ASC", "ASCH", "AS", "ASS", "Asscher Cut"],
    "Marquise"         : ["Marquise", "MQ", "MQS", "Marq"],
    "Heart"            : ["Heart", "HT", "HS", "Heart Shape", "Heart Brilliant"],
    "Square Emerald"   : ["Sq Emerald", "Square Emerald", "SQEM", "SQ EM"],
    "Square Radiant"   : ["Sq Radiant", "Square Radiant", "SQRAD", "SQ RAD", "Sqaure Radiant"],
    "Half Moon"        : ["Half Moon", "HM", "Half-Moon", "Halfmoon"],
    "Trapezoid"        : ["Trapezoid", "TRAP", "TP"],
    "Pentagonal"       : ["Pentagonal", "Pentagon", "PENT", "PT5"],
    "Hexagonal"        : ["Hexagonal", "Hexagon", "HEX"],
    "Octagonal"        : ["Octagonal", "Octagon", "OCT"],
    "Triangular"       : ["Triangular", "Triangle", "TR"],
    "Trillion"         : ["Trillion", "Trillon", "TRI", "TRIL"],
    "Kite"             : ["Kite", "KT", "Kite Shape"],
    "European Cut"     : ["European Cut", "Euro", "EUR", "European", "Old European", "Old Euro", "OEC"],
    "Baguette"         : ["Baguette", "BAG", "BG", "Bag"],
    "Tapered Baguette" : ["Tapered Baguette", "Taper Baguette", "TB", "TAP BAG", "TAPBG", "Tapered Bag", "TapBag"],
    "Old Miner"        : ["Old Miner", "Olde Miner", "Old Mine", "OM", "Old Mine Cut",
                          "Old Miners", "OldMine", "Old Mine Cusion"],
    "Rose"             : ["Rose", "Rose Cut", "Rosecut"],
}

def normalize_shape(raw_shape):
    if not raw_shape:
        return ""
    raw_lower = " ".join(str(raw_shape).strip().lower().split())
    
    # Exact/Alias check
    for standard_shape, aliases in SHAPE_MAP.items():
        for alias in aliases:
            alias_lower = " ".join(str(alias).strip().lower().split())
            if alias_lower == raw_lower:
                return standard_shape
                
    # Substring checks (ordered smartly from longest to shortest to prevent false matching)
    substring_maps = [
        ("Tapered Baguette", ["tapered baguette", "taper baguette", "taper bag", "tapbag"]),
        ("Square Emerald", ["square emerald", "sq emerald", "sqem", "sq em"]),
        ("Square Radiant", ["square radiant", "sq radiant", "sqrad", "sq rad", "sqaure radiant"]),
        ("Square Cushion", ["square cushion", "sq cushion", "cushion brilliant", "cushion cut"]),
        ("Long Cushion", ["long cushion", "cushion long", "long cusion", "elongated cushion"]),
        ("European Cut", ["european cut", "old european", "old euro", "oec"]),
        ("Old Miner", ["old miner", "old mine"]),
        ("Half Moon", ["half moon", "halfmoon"]),
        ("Baguette", ["baguette"]),
        ("Emerald", ["emerald"]),
        ("Radiant", ["radiant"]),
        ("Princess", ["princess"]),
        ("Cushion", ["cushion"]),
        ("Trillion", ["trillion", "trillon"]),
        ("Triangular", ["triangular", "triangle"]),
        ("Pentagonal", ["pentagonal", "pentagon"]),
        ("Hexagonal", ["hexagonal", "hexagon"]),
        ("Octagonal", ["octagonal", "octagon"]),
        ("Round", ["round", "rbc"]),
        ("Oval", ["oval", "moval"]),
        ("Pear", ["pear"]),
        ("Marquise", ["marquise", "marq"]),
        ("Heart", ["heart"]),
        ("Kite", ["kite"]),
        ("Rose", ["rose"]),
        ("Trapezoid", ["trapezoid", "trapeze"]),
    ]
    for standard_shape, keywords in substring_maps:
        for keyword in keywords:
            if keyword in raw_lower:
                return standard_shape
                
    return str(raw_shape).strip()

def normalize_color(raw_color):
    if not raw_color:
        return ""
    return str(raw_color).strip().upper()

def get_increase_percent(buy_rate, color, clarity):
    if buy_rate is None:
        return Decimal('0')
    
    special_colors = ["D", "E", "F"]
    special_clarities = ["VS1", "VVS2", "VVS1"]
    
    is_special = False
    if color and str(color).strip().upper() in special_colors:
        is_special = True
    if clarity and str(clarity).strip().upper() in special_clarities:
        is_special = True
        
    if buy_rate <= 80:
        return Decimal('20') if is_special else Decimal('15')
    elif buy_rate <= 85:
        return Decimal('15') if is_special else Decimal('12')
    elif buy_rate <= 90:
        return Decimal('10')
    elif buy_rate <= 95:
        return Decimal('9')
    elif buy_rate <= 100:
        return Decimal('7')
    elif buy_rate <= 115:
        return Decimal('6')
    else:
        return Decimal('5')

def is_business_day(d):
    if d.weekday() >= 5:
        return False
    if (d.month == 12 and d.day == 25) or (d.month == 1 and d.day == 1):
        return False
    return True

def get_delivery_day_date(location_str, now_la):
    loc = str(location_str or "").strip().lower()
    day = now_la.weekday()
    time_decimal = now_la.hour + now_la.minute / 60.0
    
    is_friday = (day == 4)
    is_weekend = (day >= 5)
    
    if "los angeles" in loc or loc == "la":
        if is_weekend:
            days_ahead = (7 - day) if day == 6 else 2
            target = now_la.date() + timedelta(days=days_ahead)
        elif is_friday and time_decimal >= 17.5:
            target = now_la.date() + timedelta(days=3)
        elif time_decimal < 17.5:
            target = now_la.date()
        else:
            target = now_la.date() + timedelta(days=1)
            
    elif "new york" in loc or loc == "ny":
        if is_weekend:
            days_ahead = (7 - day) if day == 6 else 2
            target = now_la.date() + timedelta(days=days_ahead)
        elif is_friday:
            if time_decimal < 14.5:
                target = now_la.date() + timedelta(days=4)
            else:
                target = now_la.date() + timedelta(days=5)
        elif time_decimal < 14.5:
            target = now_la.date() + timedelta(days=1)
        else:
            target = now_la.date() + timedelta(days=2)
            
    elif "chicago" in loc:
        if is_weekend:
            days_ahead = (7 - day) if day == 6 else 2
            target = now_la.date() + timedelta(days=days_ahead)
        elif is_friday:
            if time_decimal < 15.5:
                target = now_la.date() + timedelta(days=4)
            else:
                target = now_la.date() + timedelta(days=5)
        elif time_decimal < 15.5:
            target = now_la.date() + timedelta(days=1)
        else:
            target = now_la.date() + timedelta(days=2)
            
    else:
        if is_weekend or is_friday:
            if is_friday:
                target = now_la.date() + timedelta(days=3)
            else:
                days_ahead = (7 - day) if day == 6 else 2
                target = now_la.date() + timedelta(days=days_ahead)
        else:
            target = now_la.date() + timedelta(days=1)
            
    while not is_business_day(target):
        target += timedelta(days=1)
        
    return target

def get_delivery_day_label(target_date, today_la_date):
    if target_date == today_la_date:
        prefix = "Today"
    elif target_date == today_la_date + timedelta(days=1):
        prefix = "Tomorrow"
    else:
        prefix = target_date.strftime("%A")
        
    month_str = target_date.strftime("%b")
    return f"{prefix} {month_str} {target_date.day}"

# Case-insensitive headers mappings to diamond model fields
FIELD_MAPPINGS = {
    'vendor_stock_id': ["Barcode", "Stock #", "Stone ID", "StoneNo"],
    'shape': ["Shape"],
    'type': ["Type", "Stone Type", "Diamond Type"],
    'ct': ["Cts", "Weight", "Carat", "Carats"],
    'color': ["Color", "Colour"],
    'clarity': ["Clarity", "Cts."],
    'cut': ["Cut"],
    'polish': ["Polish"],
    'symm': ["Symm", "Symmetry"],
    'lab': ["Lab", "Laboratory"],
    'cert_number': ["Certificate No.", "Report No", "Cert No", "Report Number", "Lab Report No"],
    'fluo': ["Fluo", "Fluorescence", "Fluorescence Intensity"],
    'fluo_color': ["Fluo Color", "Fluorescence Color"],
    'length': ["Length MM", "Length"],
    'width': ["Width MM", "Width"],
    'height': ["Height MM", "Height"],
    'depth': ["Depth %", "Depth"],
    'table': ["Table %", "Table"],
    'ratio': ["L/W Ratio", "Ratio"],
    'measurements': ["Measurement", "Measurements"],
    'buyrate': ["Buy Price/Ct.", "BuyRate", "Buy Rate", "Price/Cts"],
    'buyamt': ["Buy Amount", "BuyAmt", "Buy Amt", "$/Pcs"],
    'girdle_thin': ["Girdle Thin"],
    'girdle_thick': ["Girdle Thik", "Girdle Thick"],
    'girdle_percent': ["Girdle %"],
    'girdle_condition': ["Girdle Condition"],
    'crown_height': ["Crown Height"],
    'crown_angle': ["Crown Angle"],
    'pavilion_depth': ["Pavilion Depth"],
    'pavilion_angle': ["Pavilion Angle"],
    'culet_size': ["Culet Size"],
    'status': ["Status", "Availability"],
    'location': ["Branch", "Location", "Location Name"],
    'return_timeline': ["Return Timeline", "Return Days", "Return"],
    'image_original_link': ["Image Link", "Image URL", "Photo Link", "Photo URL", "Image", "Photo", "Image original Link"],
    'certfile_link': ["View Cert", "Certfile Link", "Certificate Link", "Cert Link", "Cert File"],
    
    # Also support explicit Master Stock ID if present in the spreadsheet
    'stock_id': ["Stock ID", "StockID", "Master Stock ID"]
}

def clean_header(header):
    if not header:
        return ""
    return str(header).strip().lower().replace("_", "").replace(" ", "").replace("-", "").replace(".", "").replace("%", "")

# Generate cleaned mappings for quick lookup
CLEANED_MAPPINGS = {
    field: [clean_header(h) for h in aliases]
    for field, aliases in FIELD_MAPPINGS.items()
}

def map_headers(headers):
    """
    Returns a dictionary mapping model field names to their index in the headers row.
    """
    mapping = {}
    for idx, header in enumerate(headers):
        if header is None:
            continue
        cleaned = clean_header(header)
        if not cleaned:
            continue
        for field, aliases in CLEANED_MAPPINGS.items():
            if cleaned in aliases:
                mapping[field] = idx
                break
    return mapping

# Sanitization helper functions
def to_decimal(val):
    if val is None or str(val).strip() == "":
        return None
    if isinstance(val, (int, float, Decimal)):
        return Decimal(str(val))
    cleaned = str(val).strip().replace("$", "").replace(",", "").replace("%", "")
    try:
        return Decimal(cleaned)
    except (ValueError, InvalidOperation):
        return None

def to_str(val):
    if val is None:
        return None
    s = str(val).strip()
    return s if s != "" else None

def to_url(val):
    s = to_str(val)
    if not s:
        return None
    if s.lower().startswith(('http://', 'https://')):
        return s
    if '.' in s:
        return 'https://' + s
    return None

class BulkImportView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        """
        API endpoint that returns active vendors in JSON format.
        Used to populate the vendor dropdown dynamically inside the bulk import modal.
        If vendor_code parameter is provided, returns last import stats for that vendor.
        """
        vendor_code = request.GET.get('vendor_code')
        if vendor_code:
            from inventory.models import BulkImportHistory
            last_import = BulkImportHistory.objects.filter(vendor__code=vendor_code).order_by('-timestamp').first()
            if last_import:
                timestamp_str = last_import.timestamp.strftime('%b %d, %Y %I:%M %p')
                return JsonResponse({
                    'success': True,
                    'has_history': True,
                    'timestamp': timestamp_str,
                    'filename': last_import.filename,
                    'inserted': last_import.inserted_count,
                    'updated': last_import.updated_count,
                    'deleted': last_import.deleted_count,
                    'skipped': last_import.skipped_count,
                    'imported': last_import.imported_count,
                })
            else:
                return JsonResponse({
                    'success': True,
                    'has_history': False
                })

        vendors = Contact.objects.filter(contact_type='Vendor', status='Active').order_by('name')
        
        # Build map of code -> full name from raw vendors table where available
        vendor_names_map = {}
        try:
            from django.db import connection
            with connection.cursor() as cursor:
                cursor.execute("SELECT vendor_code, vendor_name FROM vendors;")
                for row in cursor.fetchall():
                    if row[0]:
                        vendor_names_map[row[0].upper()] = row[1]
        except Exception:
            pass

        vendor_list = []
        for v in vendors:
            code = v.code
            name = vendor_names_map.get(code.upper()) if code else None
            if not name:
                name = v.name
                if name:
                    if name.lower().startswith('vendor '):
                        name = name[7:]
                    name = name.strip()
            vendor_list.append({'code': code, 'name': name or code})
            
        # Order the dropdown options alphabetically by their display name
        vendor_list.sort(key=lambda x: x['name'].lower())
        
        return JsonResponse({'success': True, 'vendors': vendor_list})

    def post(self, request, *args, **kwargs):
        vendor_code = request.POST.get('vendor_code')
        uploaded_file = request.FILES.get('file')

        if not vendor_code:
            return JsonResponse({'success': False, 'error': 'Please select a vendor.'}, status=400)
        
        try:
            vendor = Contact.objects.get(code=vendor_code, contact_type='Vendor')
        except Contact.DoesNotExist:
            vendor_name = f"{vendor_code}"
            try:
                from django.db import connection
                with connection.cursor() as cursor:
                    cursor.execute("SELECT vendor_name FROM vendors WHERE vendor_code = %s LIMIT 1;", [vendor_code])
                    row = cursor.fetchone()
                    if row:
                        vendor_name = row[0]
                        if vendor_name.lower().startswith('vendor '):
                            vendor_name = vendor_name[7:]
                        vendor_name = vendor_name.strip()
            except Exception:
                pass
            
            vendor = Contact.objects.create(
                code=vendor_code,
                name=vendor_name,
                contact_type='Vendor',
                status='Active'
            )

        if not uploaded_file:
            return JsonResponse({'success': False, 'error': 'Please upload a file.'}, status=400)

        filename = uploaded_file.name.lower()
        file_contents = uploaded_file.read()

        rows = []
        headers = []

        # 1. Parse based on file extension
        if filename.endswith('.xlsx'):
            try:
                wb = openpyxl.load_workbook(filename=io.BytesIO(file_contents), data_only=True)
                sheet = wb.active
                # Convert cells to python values
                for r in sheet.iter_rows(values_only=True):
                    # Only keep rows that are not entirely empty
                    if any(cell is not None for cell in r):
                        rows.append(list(r))
            except Exception as e:
                return JsonResponse({'success': False, 'error': f'Failed to parse Excel file: {str(e)}'}, status=400)
        elif filename.endswith('.csv'):
            try:
                # Try UTF-8-sig first to bypass BOM, fallback to CP1252
                try:
                    text_file = io.TextIOWrapper(io.BytesIO(file_contents), encoding='utf-8-sig')
                    reader = csv.reader(text_file)
                    for r in reader:
                        if any(cell.strip() != '' for cell in r):
                            rows.append(r)
                except UnicodeDecodeError:
                    text_file = io.TextIOWrapper(io.BytesIO(file_contents), encoding='cp1252')
                    reader = csv.reader(text_file)
                    for r in reader:
                        if any(cell.strip() != '' for cell in r):
                            rows.append(r)
            except Exception as e:
                return JsonResponse({'success': False, 'error': f'Failed to parse CSV file: {str(e)}'}, status=400)
        else:
            return JsonResponse({'success': False, 'error': 'Unsupported file type. Please upload an Excel (.xlsx) or CSV (.csv) file.'}, status=400)

        if not rows:
            return JsonResponse({'success': False, 'error': 'The uploaded file is empty.'}, status=400)

        headers = rows[0]
        data_rows = rows[1:]

        if not data_rows:
            return JsonResponse({'success': False, 'error': 'No data rows found in the file.'}, status=400)

        # 2. Map headers to fields
        header_map = map_headers(headers)
        if 'stock_id' not in header_map and 'vendor_stock_id' not in header_map and 'cert_number' not in header_map:
            return JsonResponse({
                'success': False, 
                'error': f"Could not find a 'Stock ID', 'Vendor Stock ID', or 'Report No' column. Headers found: {', '.join([str(h) for h in headers if h is not None])}"
            }, status=400)

        # Retrieve return_timeline for this vendor code from database
        return_timeline_val = "7"
        try:
            from django.db import connection
            with connection.cursor() as cursor:
                cursor.execute("SELECT return_timeline FROM vendors WHERE vendor_code = %s LIMIT 1;", [vendor_code])
                row = cursor.fetchone()
                if row and row[0]:
                    return_timeline_val = str(row[0])
        except Exception:
            pass

        # 3. Process rows and persist to the database
        processed_diamonds = []
        skipped_rows = []
        
        # Cache shape default images using ShapeImage model
        shape_defaults = {}
        try:
            for si in ShapeImage.objects.all():
                if si.shape:
                    shape_defaults[str(si.shape).strip().lower()] = si.image_url
        except Exception:
            pass

        # Query max serial number (sr_no) from database
        from django.db.models import Max, Q
        max_sr_dict = Diamond.objects.aggregate(max_sr=Max('sr_no'))
        current_max_sr = max_sr_dict.get('max_sr') or 0

        la_tz = ZoneInfo("America/Los_Angeles")
        now_la = datetime.now(la_tz)

        inserted_count = 0
        updated_count = 0
        processed_ids = []

        # Pre-fetch existing vendor diamonds (including unassigned/None vendor records) to run database lookups in-memory
        vendor_diamonds = list(Diamond.objects.filter(Q(vendor=vendor) | Q(vendor__isnull=True)))
        vendor_diamonds_by_cert = {}
        vendor_diamonds_by_noncert = {}
        for d in vendor_diamonds:
            if d.cert_number:
                vendor_diamonds_by_cert[d.cert_number] = d
            if d.vendor_stock_id and d.status == 'Non-Certi':
                vendor_diamonds_by_noncert[d.vendor_stock_id] = d

        # Pre-fetch all global stock IDs in-memory for uniqueness checks
        global_stock_ids = set(Diamond.objects.values_list('stock_id', flat=True))

        try:
            with transaction.atomic():
                to_create = []
                to_update = []
                for row_idx, row in enumerate(data_rows):
                    # Ensure row has enough cells
                    row_len = len(row)
                    
                    def get_cell_val(field_name):
                        idx = header_map.get(field_name)
                        if idx is not None and idx < row_len:
                            return row[idx]
                        return None

                    vendor_stock_id = to_str(get_cell_val('vendor_stock_id'))
                    cert_number = to_str(get_cell_val('cert_number'))
                    stock_id = to_str(get_cell_val('stock_id'))
                    
                    # Format stock ID using slicing logic (slicing last 4 digits with a hyphen)
                    if not stock_id:
                        if cert_number:
                            stock_id_raw = cert_number
                        else:
                            stock_id_raw = vendor_stock_id
                        
                        if stock_id_raw:
                            if len(stock_id_raw) >= 4:
                                stock_id = stock_id_raw[:-4] + "-" + stock_id_raw[-4:]
                            else:
                                stock_id = stock_id_raw
                    
                    if not stock_id:
                        skipped_rows.append({
                            'row': row_idx + 2,
                            'stock_id': 'N/A',
                            'reason': 'Missing/empty Stock ID'
                        })
                        continue

                    # Scoped matching to selected vendor using in-memory dictionary lookup
                    existing_diamond = None
                    if cert_number:
                        existing_diamond = vendor_diamonds_by_cert.get(cert_number)
                    elif vendor_stock_id:
                        existing_diamond = vendor_diamonds_by_noncert.get(vendor_stock_id)

                    # Uniqueness checks for stock_id using in-memory set lookup
                    is_duplicate = False
                    if existing_diamond:
                        if stock_id != existing_diamond.stock_id and stock_id in global_stock_ids:
                            is_duplicate = True
                    else:
                        if stock_id in global_stock_ids:
                            is_duplicate = True

                    if is_duplicate:
                        skipped_rows.append({
                            'row': row_idx + 2,
                            'stock_id': stock_id,
                            'reason': f"Stock ID '{stock_id}' already exists in inventory."
                        })
                        continue

                    # Extract raw shape and color
                    raw_shape = to_str(get_cell_val('shape'))
                    raw_color = to_str(get_cell_val('color'))
                    
                    # Normalization logic
                    shape = normalize_shape(raw_shape)
                    color = normalize_color(raw_color)
                    clarity = to_str(get_cell_val('clarity'))

                    # Serial number increment (only increment if creating a new one, or if existing does not have one)
                    if existing_diamond and existing_diamond.sr_no is not None:
                        sr_no = existing_diamond.sr_no
                    else:
                        current_max_sr += 1
                        sr_no = current_max_sr

                    # Dimensions & Measurement logic
                    measurements = to_str(get_cell_val('measurements'))
                    length = to_decimal(get_cell_val('length'))
                    width = to_decimal(get_cell_val('width'))
                    height = to_decimal(get_cell_val('height'))
                    if not measurements and length and width and height:
                        measurements = f"{length:.2f} x {width:.2f} x {height:.2f}"
                    
                    # Ratio calculation
                    ratio = to_decimal(get_cell_val('ratio'))
                    if not ratio and length and width and width > 0:
                        try:
                            ratio = Decimal(f"{length / width:.2f}")
                        except Exception:
                            ratio = None

                    # Pricing logic with markup calculations
                    buyrate = to_decimal(get_cell_val('buyrate'))
                    buyamt = to_decimal(get_cell_val('buyamt'))
                    ct = to_decimal(get_cell_val('ct'))
                    
                    if not buyamt and buyrate and ct:
                        buyamt = buyrate * ct

                    if buyrate:
                        markup = get_increase_percent(buyrate, color, clarity)
                        price_per_rate = (buyrate * (Decimal('1') + markup / Decimal('100'))).quantize(Decimal('0.01'))
                        if buyamt:
                            sale_amt = (buyamt * (Decimal('1') + markup / Decimal('100'))).quantize(Decimal('0.01'))
                        elif ct:
                            sale_amt = (price_per_rate * ct).quantize(Decimal('0.01'))
                        else:
                            sale_amt = None
                    else:
                        price_per_rate = None
                        sale_amt = None

                    # Table & depth variables definition
                    table = to_decimal(get_cell_val('table'))
                    depth = to_decimal(get_cell_val('depth'))

                    # Availability / Status
                    status_raw = to_str(get_cell_val('status'))
                    status = 'Available'
                    if status_raw:
                        status_upper = status_raw.upper()
                        if status_upper in ["A", "STOCK"]:
                            status = 'Available'
                        else:
                            matched_status = next((choice[0] for choice in Diamond.STATUS_CHOICES if choice[0].lower() == status_raw.lower()), None)
                            if matched_status:
                                status = matched_status
                    if not cert_number:
                        status = 'Non-Certi'

                    # Delivery Day logic
                    location = to_str(get_cell_val('location'))
                    delivery_date = get_delivery_day_date(location, now_la)
                    delivery_day = get_delivery_day_label(delivery_date, now_la.date())

                    # Cert Link logic
                    lab = to_str(get_cell_val('lab'))
                    if lab and lab.strip().upper() == 'IGI' and cert_number:
                        certfile_link = f"https://www.igi.org/verify-your-report/?r={cert_number}"
                    else:
                        certfile_link = to_str(get_cell_val('certfile_link'))

                    # Image logic
                    vendor_image_url = to_str(get_cell_val('image_original_link'))
                    image_original_link = vendor_image_url
                    image_url = None
                    if vendor_image_url and vendor_image_url.lower().endswith(('.png', '.jpg', '.jpeg')):
                        image_url = vendor_image_url
                    
                    if not image_url and shape:
                        shape_key = shape.strip().lower().replace(" ", "_")
                        image_url = shape_defaults.get(shape_key)
                        if not image_url:
                            image_url = shape_defaults.get(shape.strip().lower())
                    
                    image_url = image_url or ""

                    # Save to database
                    obj = existing_diamond if existing_diamond else Diamond()
                    is_new = (obj.id is None)

                    has_changes = False
                    if existing_diamond:
                        if (existing_diamond.vendor != vendor or
                            existing_diamond.stock_id != stock_id or
                            existing_diamond.vendor_stock_id != vendor_stock_id or
                            existing_diamond.type != (to_str(get_cell_val('type')) or "CVD") or
                            existing_diamond.status != status or
                            existing_diamond.shape != shape or
                            existing_diamond.actual_shape != raw_shape or
                            existing_diamond.ct != ct or
                            existing_diamond.color != color or
                            existing_diamond.original_color != raw_color or
                            existing_diamond.clarity != clarity or
                            existing_diamond.buyrate != buyrate or
                            existing_diamond.buyamt != buyamt or
                            existing_diamond.price_per_rate != price_per_rate or
                            existing_diamond.sale_amt != sale_amt or
                            existing_diamond.lab != to_str(get_cell_val('lab')) or
                            existing_diamond.cert_number != cert_number or
                            existing_diamond.cut != to_str(get_cell_val('cut')) or
                            existing_diamond.polish != to_str(get_cell_val('polish')) or
                            existing_diamond.symm != to_str(get_cell_val('symm')) or
                            existing_diamond.measurements != measurements or
                            existing_diamond.ratio != ratio or
                            existing_diamond.table != table or
                            existing_diamond.depth != depth or
                            existing_diamond.fluo != to_str(get_cell_val('fluo')) or
                            existing_diamond.fluo_color != to_str(get_cell_val('fluo_color')) or
                            existing_diamond.girdle_thin != to_str(get_cell_val('girdle_thin')) or
                            existing_diamond.girdle_thick != to_str(get_cell_val('girdle_thick')) or
                            existing_diamond.girdle_percent != to_str(get_cell_val('girdle_percent')) or
                            existing_diamond.crown_height != to_decimal(get_cell_val('crown_height')) or
                            existing_diamond.crown_angle != to_decimal(get_cell_val('crown_angle')) or
                            existing_diamond.pavilion_depth != to_decimal(get_cell_val('pavilion_depth')) or
                            existing_diamond.pavilion_angle != to_decimal(get_cell_val('pavilion_angle')) or
                            existing_diamond.culet_size != to_str(get_cell_val('culet_size')) or
                            existing_diamond.location != location or
                            existing_diamond.return_timeline != (to_str(get_cell_val('return_timeline')) or return_timeline_val) or
                            existing_diamond.length != length or
                            existing_diamond.width != width or
                            existing_diamond.height != height or
                            existing_diamond.delivery_day != delivery_day or
                            existing_diamond.certfile_link != certfile_link or
                            existing_diamond.image_original_link != image_original_link or
                            existing_diamond.image_link != image_url or
                            existing_diamond.sr_no != sr_no):
                            has_changes = True
                    else:
                        has_changes = True

                    obj.vendor = vendor
                    obj.stock_id = stock_id
                    obj.vendor_stock_id = vendor_stock_id
                    obj.type = to_str(get_cell_val('type')) or "CVD"
                    obj.status = status
                    obj.shape = shape
                    obj.actual_shape = raw_shape
                    obj.ct = ct
                    obj.color = color
                    obj.original_color = raw_color
                    obj.clarity = clarity
                    obj.buyrate = buyrate
                    obj.buyamt = buyamt
                    obj.price_per_rate = price_per_rate
                    obj.sale_amt = sale_amt
                    obj.lab = to_str(get_cell_val('lab'))
                    obj.cert_number = cert_number
                    obj.cut = to_str(get_cell_val('cut'))
                    obj.polish = to_str(get_cell_val('polish'))
                    obj.symm = to_str(get_cell_val('symm'))
                    obj.measurements = measurements
                    obj.ratio = ratio
                    obj.table = table
                    obj.depth = depth
                    obj.fluo = to_str(get_cell_val('fluo'))
                    obj.fluo_color = to_str(get_cell_val('fluo_color'))
                    obj.girdle_thin = to_str(get_cell_val('girdle_thin'))
                    obj.girdle_thick = to_str(get_cell_val('girdle_thick'))
                    obj.girdle_percent = to_str(get_cell_val('girdle_percent'))
                    
                    obj.crown_height = to_decimal(get_cell_val('crown_height'))
                    obj.crown_angle = to_decimal(get_cell_val('crown_angle'))
                    obj.pavilion_depth = to_decimal(get_cell_val('pavilion_depth'))
                    obj.pavilion_angle = to_decimal(get_cell_val('pavilion_angle'))
                    
                    obj.culet_size = to_str(get_cell_val('culet_size'))
                    obj.location = location
                    obj.return_timeline = to_str(get_cell_val('return_timeline')) or return_timeline_val
                    obj.length = length
                    obj.width = width
                    obj.height = height
                    obj.delivery_day = delivery_day
                    obj.certfile_link = certfile_link
                    obj.image_original_link = image_original_link
                    obj.image_link = image_url
                    obj.sr_no = sr_no
                    
                    old_stock_id = obj.stock_id if not is_new else None

                    if is_new:
                        obj.created_at = timezone.now()
                        obj.updated_at = timezone.now()
                        to_create.append(obj)
                        global_stock_ids.add(stock_id)
                        inserted_count += 1
                    else:
                        processed_ids.append(obj.id)
                        if has_changes:
                            obj.updated_at = timezone.now()
                            to_update.append(obj)
                            if old_stock_id and old_stock_id in global_stock_ids:
                                global_stock_ids.remove(old_stock_id)
                            global_stock_ids.add(stock_id)
                            updated_count += 1

                    # Construct in-memory data dict (serializing decimals for JSON safety)
                    processed_diamonds.append({
                        'stock_id': stock_id,
                        'vendor_stock_id': vendor_stock_id,
                        'type': obj.type,
                        'status': status,
                        'shape': shape,
                        'actual_shape': raw_shape,
                        'ct': str(ct) if ct is not None else None,
                        'color': color,
                        'original_color': raw_color,
                        'clarity': clarity,
                        'buyrate': str(buyrate) if buyrate is not None else None,
                        'buyamt': str(buyamt) if buyamt is not None else None,
                        'price_per_rate': str(price_per_rate) if price_per_rate is not None else None,
                        'sale_amt': str(sale_amt) if sale_amt is not None else None,
                        'lab': obj.lab,
                        'cert_number': cert_number,
                        'cut': obj.cut,
                        'polish': obj.polish,
                        'symm': obj.symm,
                        'measurements': measurements,
                        'ratio': str(ratio) if ratio is not None else None,
                        'table': str(table) if table is not None else None,
                        'depth': str(depth) if depth is not None else None,
                        'fluo': obj.fluo,
                        'fluo_color': obj.fluo_color,
                        'girdle_thin': obj.girdle_thin,
                        'girdle_thick': obj.girdle_thick,
                        'girdle_percent': obj.girdle_percent,
                        'crown_height': str(obj.crown_height) if obj.crown_height is not None else None,
                        'crown_angle': str(obj.crown_angle) if obj.crown_angle is not None else None,
                        'pavilion_depth': str(obj.pavilion_depth) if obj.pavilion_depth is not None else None,
                        'pavilion_angle': str(obj.pavilion_angle) if obj.pavilion_angle is not None else None,
                        'culet_size': obj.culet_size,
                        'location': location,
                        'return_timeline': obj.return_timeline,
                        'length': str(length) if length is not None else None,
                        'width': str(width) if width is not None else None,
                        'height': str(height) if height is not None else None,
                        'delivery_day': delivery_day,
                        'certfile_link': certfile_link,
                        'image_original_link': image_original_link,
                        'image_url': image_url,
                        'sr_no': sr_no,
                    })

                # Perform bulk database operations
                if to_create:
                    created_objs = Diamond.objects.bulk_create(to_create, batch_size=1000)
                    for obj in created_objs:
                        processed_ids.append(obj.id)
                
                if to_update:
                    UPDATE_FIELDS = [
                        'vendor', 'stock_id', 'vendor_stock_id', 'type', 'status', 'shape', 'actual_shape',
                        'ct', 'color', 'original_color', 'clarity', 'buyrate', 'buyamt', 'price_per_rate',
                        'sale_amt', 'lab', 'cert_number', 'cut', 'polish', 'symm', 'measurements', 'ratio',
                        'table', 'depth', 'fluo', 'fluo_color', 'girdle_thin', 'girdle_thick', 'girdle_percent',
                        'crown_height', 'crown_angle', 'pavilion_depth', 'pavilion_angle', 'culet_size',
                        'location', 'return_timeline', 'length', 'width', 'height', 'delivery_day',
                        'certfile_link', 'image_original_link', 'image_link', 'sr_no', 'updated_at'
                    ]
                    Diamond.objects.bulk_update(to_update, fields=UPDATE_FIELDS, batch_size=1000)

                # Delete stale records for this vendor
                deleted_count, _ = Diamond.objects.filter(vendor=vendor).exclude(id__in=processed_ids).delete()

                # Save bulk import history log
                from inventory.models import BulkImportHistory
                BulkImportHistory.objects.create(
                    vendor=vendor,
                    filename=uploaded_file.name,
                    inserted_count=inserted_count,
                    updated_count=updated_count,
                    deleted_count=deleted_count,
                    skipped_count=len(skipped_rows),
                    imported_count=inserted_count + updated_count,
                    user=request.user if request.user.is_authenticated else None
                )
        except Exception as e:
            return JsonResponse({'success': False, 'error': f'Database sync error: {str(e)}'}, status=500)

        return JsonResponse({
            'success': True,
            'imported': inserted_count + updated_count,
            'inserted': inserted_count,
            'updated': updated_count,
            'deleted': deleted_count,
            'skipped_count': len(skipped_rows),
            'skipped': skipped_rows,
            'processed_diamonds': processed_diamonds
        })


class BulkImportHistoryView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        from inventory.models import BulkImportHistory
        history = BulkImportHistory.objects.select_related('vendor', 'user').all().order_by('-timestamp')[:50]
        history_list = []
        for h in history:
            history_list.append({
                'id': h.id,
                'vendor_name': h.vendor.name if h.vendor else 'Unknown',
                'vendor_code': h.vendor.code if h.vendor else '',
                'timestamp': h.timestamp.strftime('%b %d, %Y %I:%M %p'),
                'filename': h.filename,
                'inserted': h.inserted_count,
                'updated': h.updated_count,
                'deleted': h.deleted_count,
                'skipped': h.skipped_count,
                'imported': h.imported_count,
                'username': h.user.username if h.user else 'System'
            })
        return JsonResponse({'success': True, 'history': history_list})

