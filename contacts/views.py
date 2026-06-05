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
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('contacts:list')
    else:
        form = ContactForm()
    return render(request, 'contacts/contact_form.html', {'form': form})

