import os
import django

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'diamdash_crm.settings')
django.setup()

from inventory.models import Diamond
from contacts.models import Contact

def seed_vendors():
    print("--- Scanning Supabase for vendor codes ---")
    
    # Query all unique vendor_id values currently present in the diamonds table
    unique_vendor_codes = Diamond.objects.values_list('vendor__code', flat=True).distinct()
    # If the above query does not resolve properly due to unmanaged constraints, fetch raw values:
    # unique_vendor_codes = Diamond.objects.values_list('vendor_id', flat=True).distinct()
    
    print(f"Found vendor codes in Supabase diamonds table. Seeding...")
    
    created_count = 0
    # Let's fallback to raw database scan if ForeignKey parsing has issues
    from django.db import connection
    with connection.cursor() as cursor:
        cursor.execute("SELECT DISTINCT vendor_id FROM diamonds WHERE vendor_id IS NOT NULL AND vendor_id != '';")
        rows = cursor.fetchall()
        codes = [row[0] for row in rows]
        
    for code in codes:
        # Create a placeholder contact/vendor in the contacts table if it doesn't exist
        contact, created = Contact.objects.get_or_create(
            code=code,
            defaults={
                'name': f"Vendor {code}",
                'company': f"Vendor Company {code}",
                'contact_type': 'Vendor',
                'status': 'Active'
            }
        )
        if created:
            print(f"Created vendor contact: {code}")
            created_count += 1
            
    print(f"\nCompleted! Seeded {created_count} new vendor contacts into the Contact directory.")

if __name__ == '__main__':
    seed_vendors()
