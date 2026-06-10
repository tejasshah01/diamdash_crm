from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from .models import Contact
from .forms import ContactForm

@login_required
def contacts_list(request):
    # Filter by contact type from GET params
    contact_type = request.GET.get('type', '')
    
    contacts = Contact.objects.all()
    if contact_type:
        contacts = contacts.filter(contact_type=contact_type)
        
    contacts = contacts.order_by('name')
    
    context = {
        'contacts': contacts,
        'selected_type': contact_type,
    }
    return render(request, 'contacts/list.html', context)

@login_required
def contact_create(request):
    # Support ?next= and ?type= query params
    next_url = request.GET.get('next', request.POST.get('next', ''))
    prefill_type = request.GET.get('type', request.POST.get('prefill_type', ''))

    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            if next_url:
                return redirect(next_url)
            return redirect('contacts:list')
    else:
        # Pre-fill contact_type from ?type= query param
        initial = {}
        if prefill_type:
            initial['contact_type'] = prefill_type
        form = ContactForm(initial=initial)

    return render(request, 'contacts/contact_form.html', {
        'form': form,
        'next_url': next_url,
        'prefill_type': prefill_type,
    })


from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
import json

@login_required
@csrf_exempt
@require_POST
def ajax_create_vendor(request):
    try:
        data = json.loads(request.body)
        name = data.get('name', '').strip()
        code = data.get('code', '').strip()
        company = data.get('company', '').strip()
        phone = data.get('phone', '').strip()
        email = data.get('email', '').strip()
        city = data.get('city', '').strip()
        
        if not name or not code:
            return JsonResponse({'success': False, 'error': 'Name and Code are required.'}, status=400)
            
        # Check if code already exists
        if Contact.objects.filter(code=code).exists():
            return JsonResponse({'success': False, 'error': f'A contact with code "{code}" already exists.'}, status=400)
            
        contact = Contact.objects.create(
            name=name,
            code=code,
            company=company,
            phone=phone,
            email=email,
            city=city,
            contact_type='Vendor',
            status='Active'
        )
        return JsonResponse({
            'success': True,
            'vendor': {
                'id': contact.id,
                'code': contact.code,
                'name': contact.name,
                'company': contact.company,
                'display': f"{contact.name} ({contact.company or 'Vendor'})"
            }
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)
