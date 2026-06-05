from django import forms
from .models import Diamond
from contacts.models import Contact

class DiamondForm(forms.ModelForm):
    class Meta:
        model = Diamond
        fields = [
            'stock_id', 'status', 'shape', 'ct', 'color', 'clarity',
            'price_per_rate', 'sale_amt', 'buyrate', 'buyamt', 'lab', 'cert_number',
            'cut', 'polish', 'symm', 'measurements', 'ratio', 'table', 'depth',
            'fluo', 'fluo_color', 'girdle_thin', 'girdle_thick', 'girdle_percent',
            'crown_height', 'crown_angle', 'pavilion_angle', 'girdle_condition',
            'culet_size', 'video_link', 'image_link', 'ai_image_link', 'vendor'
        ]
        widgets = {
            'stock_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. D-2026-105'}),
            'status': forms.Select(attrs={'class': 'form-control'}),
            'shape': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Round Brilliant'}),
            'ct': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.001', 'placeholder': 'Carat weight'}),
            'color': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. D'}),
            'clarity': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. VVS1'}),
            'price_per_rate': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': 'Sale Rate per Carat'}),
            'sale_amt': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': 'Total Sale Amount'}),
            'buyrate': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'buyamt': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'lab': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. GIA'}),
            'cert_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Certificate number'}),
            'cut': forms.TextInput(attrs={'class': 'form-control'}),
            'polish': forms.TextInput(attrs={'class': 'form-control'}),
            'symm': forms.TextInput(attrs={'class': 'form-control'}),
            'measurements': forms.TextInput(attrs={'class': 'form-control'}),
            'ratio': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.001'}),
            'table': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'depth': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'fluo': forms.TextInput(attrs={'class': 'form-control'}),
            'fluo_color': forms.TextInput(attrs={'class': 'form-control'}),
            'girdle_thin': forms.TextInput(attrs={'class': 'form-control'}),
            'girdle_thick': forms.TextInput(attrs={'class': 'form-control'}),
            'girdle_percent': forms.TextInput(attrs={'class': 'form-control'}),
            'crown_height': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.001'}),
            'crown_angle': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.001'}),
            'pavilion_angle': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.001'}),
            'girdle_condition': forms.TextInput(attrs={'class': 'form-control'}),
            'culet_size': forms.TextInput(attrs={'class': 'form-control'}),
            'video_link': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://video-url...'}),
            'image_link': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://image-url...'}),
            'ai_image_link': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://ai-image-url...'}),
            'vendor': forms.Select(attrs={'class': 'form-control'}),
        }
