from django import forms
from .models import Diamond
from contacts.models import Contact


# Predefined choices for dropdown fields
SHAPE_CHOICES = [('', '-- Select --')] + [(s, s) for s in [
    'Round', 'Oval', 'Pear', 'Emerald', 'Princess', 'Radiant',
    'Marquise', 'Asscher', 'Heart', 'Cushion', 'Long Cushion', 'Square Cushion',
    'Triangular', 'Trillion', 'Baguette', 'Trapezoid',
    'European Cut', 'Half Moon', 'Hexagonal', 'Kite',
    'Octagonal', 'Old Miner', 'Pentagonal', 'Rose',
    'Square Emerald', 'Square Radiant', 'Star', 'Tapered Baguette',
]]

COLOR_CHOICES = [('', '-- Select --')] + [(c, c) for c in [
    'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M',
    'N', 'O', 'P', 'Q', 'R', 'S', 'T', 'U', 'V',
    'W', 'X', 'Y', 'Z', 'Fancy',
]]

CLARITY_CHOICES = [('', '-- Select --')] + [(c, c) for c in [
    'FL', 'IF', 'VVS1', 'VVS2', 'VS1', 'VS2', 'SI1', 'SI2', 'I1', 'I2', 'I3',
]]

LAB_CHOICES = [('', '-- Select --')] + [(l, l) for l in [
    'IGI', 'GIA', 'HRD', 'GCAL', 'AGS', 'NO-CERT',
]]

CUT_CHOICES = [
    ('', '-- Select --'),
    ('ID', 'Ideal'),
    ('EX', 'Excellent'),
    ('VG', 'Very Good'),
    ('GD', 'Good'),
    ('FR', 'Fair'),
    ('Poor', 'Poor'),
]

POLISH_CHOICES = [
    ('', '-- Select --'),
    ('EX', 'Excellent'),
    ('VG', 'Very Good'),
    ('GD', 'Good'),
    ('FR', 'Fair'),
    ('Poor', 'Poor'),
]

SYMMETRY_CHOICES = [
    ('', '-- Select --'),
    ('EX', 'Excellent'),
    ('VG', 'Very Good'),
    ('GD', 'Good'),
    ('FR', 'Fair'),
    ('Poor', 'Poor'),
]

FLUORESCENCE_CHOICES = [
    ('', '-- Select --'),
    ('NONE', 'None'),
    ('FNT', 'Faint'),
    ('MED', 'Medium'),
    ('STG', 'Strong'),
    ('VS', 'Very Strong'),
]

STATUS_CHOICES = [('', '-- Select --')] + [
    ('Available', 'Available'),
    ('On Memo', 'On Memo'),
    ('Sold', 'Sold'),
    ('Non-Certi', 'Non-Certi'),
    ('Hold', 'Hold'),
]


class DiamondForm(forms.ModelForm):
    # Extra file upload fields (not on the model)
    image_file = forms.FileField(
        required=False,
        widget=forms.ClearableFileInput(attrs={
            'class': 'file-upload-input',
            'accept': 'image/*',
            'id': 'id_image_file',
        }),
        label='Diamond Image',
        help_text='Upload a diamond photo (PNG, JPG, WebP)',
    )
    certificate_file = forms.FileField(
        required=False,
        widget=forms.ClearableFileInput(attrs={
            'class': 'file-upload-input',
            'accept': 'image/*,.pdf',
            'id': 'id_certificate_file',
        }),
        label='Certificate File',
        help_text='Upload a certificate (PDF or image)',
    )

    class Meta:
        model = Diamond
        fields = [
            # Basic Identifiers
            'stock_id', 'vendor_stock_id', 'status',
            # Stone Characteristics
            'shape', 'ct', 'color', 'clarity',
            'cut', 'polish', 'symm', 'fluo', 'fluo_color',
            # Proportions & Measurements
            'measurements', 'ratio', 'table', 'depth',
            'length', 'width', 'height',
            # Girdle Details
            'girdle_thin', 'girdle_thick', 'girdle_percent', 'girdle_condition',
            # Crown & Pavilion
            'crown_height', 'crown_angle',
            'pavilion_angle', 'pavilion_depth',
            # Other Stone Details
            'culet_size',
            # Lab & Certification
            'lab', 'cert_number',
            # Pricing
            'buyrate', 'buyamt', 'price_per_rate', 'sale_amt',
            # Origin & Logistics
            'vendor', 'location', 'delivery_day', 'return_timeline',
            # Media
            'video_link',
            'image_link',
            'certfile_link',
        ]
        widgets = {
            # Basic Identifiers
            'stock_id': forms.TextInput(attrs={
                'class': 'form-control', 'placeholder': 'e.g. D-2026-105',
            }),
            'vendor_stock_id': forms.TextInput(attrs={
                'class': 'form-control', 'placeholder': 'Vendor stock reference',
            }),
            'status': forms.Select(
                choices=STATUS_CHOICES,
                attrs={'class': 'form-control'},
            ),
            # Stone Characteristics
            'shape': forms.Select(
                choices=SHAPE_CHOICES,
                attrs={'class': 'form-control'},
            ),
            'ct': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '0.001', 'placeholder': '0.000',
            }),
            'color': forms.Select(
                choices=COLOR_CHOICES,
                attrs={'class': 'form-control'},
            ),
            'clarity': forms.Select(
                choices=CLARITY_CHOICES,
                attrs={'class': 'form-control'},
            ),
            'cut': forms.Select(
                choices=CUT_CHOICES,
                attrs={'class': 'form-control'},
            ),
            'polish': forms.Select(
                choices=POLISH_CHOICES,
                attrs={'class': 'form-control'},
            ),
            'symm': forms.Select(
                choices=SYMMETRY_CHOICES,
                attrs={'class': 'form-control'},
            ),
            'fluo': forms.Select(
                choices=FLUORESCENCE_CHOICES,
                attrs={'class': 'form-control'},
            ),
            'fluo_color': forms.TextInput(attrs={
                'class': 'form-control', 'placeholder': 'Fluorescence color if any',
            }),
            # Proportions & Measurements
            'measurements': forms.TextInput(attrs={
                'class': 'form-control', 'placeholder': 'e.g. 6.50 - 6.55 x 4.00',
            }),
            'ratio': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '0.01', 'placeholder': 'L/W Ratio',
            }),
            'table': forms.NumberInput(attrs={
                'class': 'form-control', 'placeholder': 'Table % (e.g. 57)',
            }),
            'depth': forms.NumberInput(attrs={
                'class': 'form-control', 'placeholder': 'Depth % (e.g. 61.5)',
            }),
            'length': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '0.01', 'placeholder': 'Length (mm)',
            }),
            'width': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '0.01', 'placeholder': 'Width (mm)',
            }),
            'height': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '0.01', 'placeholder': 'Height (mm)',
            }),
            # Girdle Details
            'girdle_thin': forms.TextInput(attrs={
                'class': 'form-control', 'placeholder': 'e.g. Thin',
            }),
            'girdle_thick': forms.TextInput(attrs={
                'class': 'form-control', 'placeholder': 'e.g. Thick',
            }),
            'girdle_percent': forms.TextInput(attrs={
                'class': 'form-control', 'placeholder': 'e.g. 3.5%',
            }),
            'girdle_condition': forms.TextInput(attrs={
                'class': 'form-control', 'placeholder': 'e.g. Faceted',
            }),
            # Crown & Pavilion
            'crown_height': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '0.001', 'placeholder': '0.000',
            }),
            'crown_angle': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '0.001', 'placeholder': '0.000',
            }),
            'pavilion_angle': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '0.001', 'placeholder': '0.000',
            }),
            'pavilion_depth': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '0.001', 'placeholder': '0.000',
            }),
            # Other Stone Details
            'culet_size': forms.TextInput(attrs={
                'class': 'form-control', 'placeholder': 'e.g. None',
            }),
            # Lab & Certification
            'lab': forms.Select(
                choices=LAB_CHOICES,
                attrs={'class': 'form-control'},
            ),
            'cert_number': forms.TextInput(attrs={
                'class': 'form-control', 'placeholder': 'Certificate number',
            }),
            # Pricing
            'buyrate': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '0.01', 'placeholder': '0.00',
            }),
            'buyamt': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '0.01', 'placeholder': '0.00',
            }),
            'price_per_rate': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '0.01', 'placeholder': '0.00',
            }),
            'sale_amt': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '0.01', 'placeholder': '0.00',
            }),
            # Origin & Logistics
            'vendor': forms.Select(attrs={'class': 'form-control'}),
            'location': forms.TextInput(attrs={
                'class': 'form-control', 'placeholder': 'e.g. Mumbai Office',
            }),
            'delivery_day': forms.DateInput(attrs={
                'class': 'form-control', 'type': 'date',
            }),
            'return_timeline': forms.TextInput(attrs={
                'class': 'form-control', 'placeholder': 'e.g. 7 days',
            }),
            # Media
            'video_link': forms.URLInput(attrs={
                'class': 'form-control', 'placeholder': 'https://video-url...',
            }),
            'image_link': forms.URLInput(attrs={
                'class': 'form-control', 'placeholder': 'Or paste image URL...',
            }),
            'certfile_link': forms.URLInput(attrs={
                'class': 'form-control', 'placeholder': 'Or paste certificate URL...',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Filter vendor dropdown to show only Vendor-type contacts
        self.fields['vendor'].queryset = Contact.objects.filter(
            contact_type='Vendor'
        ).order_by('name')
        self.fields['vendor'].empty_label = '-- Select Vendor --'
        self.fields['vendor'].required = False

        # If shape is set on instance, normalize it for display in standard dropdown choices
        if self.instance and self.instance.pk and self.instance.shape:
            from .views_bulk import normalize_shape
            normalized = normalize_shape(self.instance.shape)
            if normalized:
                self.initial['shape'] = normalized

    def clean_shape(self):
        shape = self.cleaned_data.get('shape')
        if shape:
            from .views_bulk import normalize_shape
            return normalize_shape(shape)
        return shape
