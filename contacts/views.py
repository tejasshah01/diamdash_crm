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
