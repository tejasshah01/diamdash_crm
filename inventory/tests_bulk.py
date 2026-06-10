import io
import importlib
from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from contacts.models import Contact
from inventory.models import Diamond, ShapeImage
from django.conf import settings

# In-memory migration patch: make models managed during tests so that their tables are created
try:
    migration_module = importlib.import_module('inventory.migrations.0001_initial')
    for op in migration_module.Migration.operations:
        if getattr(op, 'name', '').lower() in ['diamond', 'shapeimage']:
            op.options['managed'] = True
except Exception as e:
    pass

class BulkImportTestCase(TestCase):
    def setUp(self):
        # Create test user and login
        self.username = 'testimportuser'
        self.password = 'pass1234'
        self.user = User.objects.create_user(username=self.username, password=self.password)
        
        self.client = Client()
        self.client.login(username=self.username, password=self.password)
        
        # Create test vendor
        self.vendor = Contact.objects.create(
            code='VND-TEST-001',
            name='Test Bulk Vendor',
            company='Bulk Co',
            contact_type='Vendor',
            status='Active'
        )
        
        # Seed ShapeImage table for testing
        ShapeImage.objects.create(shape='Round', image_url='https://upload.meeshosupplyassets.com/cataloging/1776970300106/Round.png')
        ShapeImage.objects.create(shape='Oval', image_url='https://upload.meeshosupplyassets.com/cataloging/1776970177200/Oval.png')
        
        self.import_url = reverse('inventory:bulk_import')

    def test_get_vendors_list(self):
        """Test GET request returns list of active vendors in JSON format"""
        response = self.client.get(self.import_url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertIn('vendors', data)
        self.assertEqual(len(data['vendors']), 1)
        self.assertEqual(data['vendors'][0]['code'], 'VND-TEST-001')

    def test_post_missing_vendor(self):
        """Test POST request validation: error when vendor is missing"""
        response = self.client.post(self.import_url, {'vendor_code': ''})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()['success'])
        self.assertEqual(response.json()['error'], 'Please select a vendor.')

    def test_post_missing_file(self):
        """Test POST request validation: error when file is missing"""
        response = self.client.post(self.import_url, {'vendor_code': 'VND-TEST-001'})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()['success'])
        self.assertEqual(response.json()['error'], 'Please upload a file.')

    def test_bulk_import_csv_success(self):
        """Test successful bulk import of diamonds using CSV format (Preview Mode)"""
        csv_data = (
            "Barcode,Shape,Weight,Color,Clarity,Buy Rate,Lab,Report No,Branch\n"
            "STK001,Round Brilliant,1.05,D,IF,12000,GIA,GIA-11111,Los Angeles\n"
            "STK002,Oval Brilliant,2.15,E,VVS1,15000,IGI,IGI-22222,New York\n"
        )
        
        csv_file = io.BytesIO(csv_data.encode('utf-8'))
        csv_file.name = 'diamonds.csv'
        
        response = self.client.post(self.import_url, {
            'vendor_code': 'VND-TEST-001',
            'file': csv_file
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['imported'], 2)
        self.assertEqual(data['skipped_count'], 0)
        
        # Verify diamonds DO exist in DB now (Phase 3 database persistence)
        self.assertEqual(Diamond.objects.count(), 2)
        
        # Verify first diamond fields in DB
        d1_db = Diamond.objects.get(stock_id='GIA-1-1111')
        self.assertEqual(d1_db.shape, 'Round')
        self.assertEqual(d1_db.actual_shape, 'Round Brilliant')
        self.assertEqual(d1_db.ct, Decimal('1.050'))
        self.assertEqual(d1_db.color, 'D')
        self.assertEqual(d1_db.original_color, 'D')
        self.assertEqual(d1_db.clarity, 'IF')
        self.assertEqual(d1_db.buyrate, Decimal('12000.00'))
        self.assertEqual(d1_db.price_per_rate, Decimal('12600.00'))
        self.assertEqual(d1_db.sale_amt, Decimal('13230.00'))
        
        # Verify second diamond fields in DB
        d2_db = Diamond.objects.get(stock_id='IGI-2-2222')
        self.assertEqual(d2_db.shape, 'Oval')
        self.assertEqual(d2_db.actual_shape, 'Oval Brilliant')
        self.assertEqual(d2_db.ct, Decimal('2.150'))
        self.assertEqual(d2_db.price_per_rate, Decimal('15750.00'))
        self.assertEqual(d2_db.certfile_link, 'https://www.igi.org/verify-your-report/?r=IGI-22222')

        processed = data['processed_diamonds']
        self.assertEqual(len(processed), 2)
        
        d1 = processed[0]
        self.assertEqual(d1['shape'], 'Round')
        self.assertEqual(d1['actual_shape'], 'Round Brilliant')
        self.assertEqual(d1['ct'], '1.05')
        self.assertEqual(d1['color'], 'D')
        self.assertEqual(d1['original_color'], 'D')
        self.assertEqual(d1['clarity'], 'IF')
        self.assertEqual(d1['buyrate'], '12000')
        # SaleRate = 12000 + 5% (BuyRate > 115) = 12600.00
        self.assertEqual(d1['price_per_rate'], '12600.00')
        # SaleAmt = 12600 * 1.05 = 13230.00
        self.assertEqual(d1['sale_amt'], '13230.00')
        self.assertEqual(d1['stock_id'], 'GIA-1-1111') # cert: GIA-11111 -> GIA-1-1111
        
        d2 = processed[1]
        self.assertEqual(d2['shape'], 'Oval')
        self.assertEqual(d2['actual_shape'], 'Oval Brilliant')
        self.assertEqual(d2['ct'], '2.15')
        # SaleRate = 15000 + 5% = 15750.00
        self.assertEqual(d2['price_per_rate'], '15750.00')
        self.assertEqual(d2['certfile_link'], 'https://www.igi.org/verify-your-report/?r=IGI-22222')
        self.assertEqual(d2['stock_id'], 'IGI-2-2222') # cert: IGI-22222 -> IGI-2-2222


    def test_bulk_import_csv_duplicate_skip(self):
        """Test that duplicate stock_id rows are skipped and reported"""
        # Pre-create a diamond with stock_id 'ST-KDUP' (which is sliced 'STKDUP')
        Diamond.objects.create(
            stock_id='ST-KDUP',
            shape='Pear',
            ct=1.50,
            status='Available'
        )
        
        # STKDUP is mapped directly by cert / barcode and slices to ST-KDUP
        csv_data = (
            "Barcode,Shape,Weight,Color,Clarity,Report No\n"
            "STK-NEW,Round,1.05,D,IF,STK-NEW\n"
            "STKDUP,Oval,2.15,E,VVS1,STKDUP\n"  # Slices to ST-KDUP, which exists, so skipped
        )
        
        csv_file = io.BytesIO(csv_data.encode('utf-8'))
        csv_file.name = 'diamonds.csv'
        
        response = self.client.post(self.import_url, {
            'vendor_code': 'VND-TEST-001',
            'file': csv_file
        })
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['imported'], 1)
        self.assertEqual(data['skipped_count'], 1)
        
        # Verify details of skipped row
        self.assertEqual(data['skipped'][0]['stock_id'], 'ST-KDUP')
        self.assertIn('already exists', data['skipped'][0]['reason'])

    def test_bulk_import_csv_missing_stock_id(self):
        """Test that rows with missing or empty Stock ID are skipped"""
        csv_data = (
            "Barcode,Shape,Weight,Color,Clarity\n"
            ",Round,1.05,D,IF\n"  # Missing barcode and cert, so skipped
        )
        
        csv_file = io.BytesIO(csv_data.encode('utf-8'))
        csv_file.name = 'diamonds.csv'
        
        response = self.client.post(self.import_url, {
            'vendor_code': 'VND-TEST-001',
            'file': csv_file
        })
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['imported'], 0)
        self.assertEqual(data['skipped_count'], 1)
        self.assertEqual(data['skipped'][0]['reason'], 'Missing/empty Stock ID')

    def test_bulk_import_updates_and_stale_deletions(self):
        """Test that existing vendor diamonds are updated and stale vendor diamonds are deleted, leaving other vendors untouched"""
        # Create another vendor
        other_vendor = Contact.objects.create(
            code='VND-OTHER-999',
            name='Other Vendor',
            contact_type='Vendor',
            status='Active'
        )
        
        # 1. Pre-create diamonds in DB
        # This one is certified and belongs to our target vendor -> should be UPDATED
        Diamond.objects.create(
            stock_id='GIA-1-1111',
            cert_number='GIA-11111',
            vendor=self.vendor,
            shape='Pear',
            ct=1.00,
            status='Available'
        )
        
        # This one is non-certified and belongs to our target vendor -> should be UPDATED
        Diamond.objects.create(
            stock_id='ST-K-NONCERT',
            vendor_stock_id='STK-NONCERT',
            vendor=self.vendor,
            shape='Oval',
            ct=2.00,
            status='Non-Certi'
        )
        
        # This one belongs to our target vendor but is NOT in the import file -> should be DELETED (stale)
        Diamond.objects.create(
            stock_id='GIA-9-9999',
            cert_number='GIA-99999',
            vendor=self.vendor,
            shape='Heart',
            ct=1.50,
            status='Available'
        )
        
        # This one belongs to a DIFFERENT vendor and is NOT in the import file -> should NOT be deleted
        other_diamond = Diamond.objects.create(
            stock_id='GIA-8-8888',
            cert_number='GIA-88888',
            vendor=other_vendor,
            shape='Round',
            ct=3.00,
            status='Available'
        )
        
        # 2. Upload CSV containing:
        # - Updated info for 'GIA-11111' (ct=1.25, color='E')
        # - Updated info for 'STK-NONCERT' (ct=2.50)
        # - A new diamond 'GIA-55555' (should be INSERTED)
        csv_data = (
            "Barcode,Shape,Weight,Color,Clarity,Report No\n"
            "STK001,Pear,1.25,E,VS1,GIA-11111\n"
            "STK-NONCERT,Oval,2.50,F,VVS2,\n"
            "STK003,Round,0.90,D,IF,GIA-55555\n"
        )
        
        csv_file = io.BytesIO(csv_data.encode('utf-8'))
        csv_file.name = 'diamonds.csv'
        
        response = self.client.post(self.import_url, {
            'vendor_code': 'VND-TEST-001',
            'file': csv_file
        })
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['imported'], 3)
        self.assertEqual(data['inserted'], 1)
        self.assertEqual(data['updated'], 2)
        self.assertEqual(data['deleted'], 1)
        self.assertEqual(data['skipped_count'], 0)
        
        # 3. Assertions on Database State
        # - Target vendor has exactly 3 diamonds: updated GIA-11111, updated STK-NONCERT, new GIA-55555
        self.assertEqual(Diamond.objects.filter(vendor=self.vendor).count(), 3)
        
        # - Updated certified diamond
        d1 = Diamond.objects.get(vendor=self.vendor, cert_number='GIA-11111')
        self.assertEqual(d1.ct, Decimal('1.250'))
        self.assertEqual(d1.color, 'E')
        self.assertEqual(d1.shape, 'Pear')
        
        # - Updated non-certified diamond
        d2 = Diamond.objects.get(vendor=self.vendor, vendor_stock_id='STK-NONCERT')
        self.assertEqual(d2.ct, Decimal('2.500'))
        self.assertEqual(d2.color, 'F')
        
        # - Newly inserted certified diamond (stock_id: GIA-5-5555)
        d3 = Diamond.objects.get(vendor=self.vendor, cert_number='GIA-55555')
        self.assertEqual(d3.ct, Decimal('0.900'))
        self.assertEqual(d3.stock_id, 'GIA-5-5555')
        
        # - Stale diamond was deleted
        self.assertFalse(Diamond.objects.filter(stock_id='GIA-9-9999').exists())
        
        # - Other vendor's diamond is untouched
        self.assertTrue(Diamond.objects.filter(stock_id='GIA-8-8888').exists())

        # 4. Re-upload the exact same CSV data again
        csv_file_re = io.BytesIO(csv_data.encode('utf-8'))
        csv_file_re.name = 'diamonds.csv'
        
        response_re = self.client.post(self.import_url, {
            'vendor_code': 'VND-TEST-001',
            'file': csv_file_re
        })
        
        self.assertEqual(response_re.status_code, 200)
        data_re = response_re.json()
        self.assertTrue(data_re['success'])
        
        # Verify that nothing was inserted, updated, or deleted since the data is identical
        self.assertEqual(data_re['imported'], 0)
        self.assertEqual(data_re['inserted'], 0)
        self.assertEqual(data_re['updated'], 0)
        self.assertEqual(data_re['deleted'], 0)
        self.assertEqual(data_re['skipped_count'], 0)
        
        # Database counts should remain exactly the same
        self.assertEqual(Diamond.objects.filter(vendor=self.vendor).count(), 3)

    def test_bulk_import_history_logging(self):
        """Test that history log records are saved correctly on successful bulk imports"""
        from inventory.models import BulkImportHistory
        
        csv_data = (
            "Barcode,Shape,Weight,Color,Clarity,Report No,Branch\n"
            "STK999,Round Brilliant,1.55,D,VS1,GIA-99999,Los Angeles\n"
        )
        csv_file = io.BytesIO(csv_data.encode('utf-8'))
        csv_file.name = 'test_upload.csv'
        
        # Verify no history exists initially
        self.assertEqual(BulkImportHistory.objects.count(), 0)
        
        response = self.client.post(self.import_url, {
            'vendor_code': 'VND-TEST-001',
            'file': csv_file
        })
        self.assertEqual(response.status_code, 200)
        
        # Verify a history record is created with correct statistics
        self.assertEqual(BulkImportHistory.objects.count(), 1)
        history = BulkImportHistory.objects.first()
        self.assertEqual(history.vendor, self.vendor)
        self.assertEqual(history.filename, 'test_upload.csv')
        self.assertEqual(history.inserted_count, 1)
        self.assertEqual(history.updated_count, 0)
        self.assertEqual(history.deleted_count, 0)
        self.assertEqual(history.imported_count, 1)
        self.assertEqual(history.user, self.user)

    def test_bulk_import_vendor_last_upload_api(self):
        """Test the GET API for checking a vendor's last uploaded details"""
        # 1. Check vendor last import when no history exists
        response = self.client.get(self.import_url, {'vendor_code': 'VND-TEST-001'})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertFalse(data['has_history'])
        
        # 2. Seed a history log
        from inventory.models import BulkImportHistory
        BulkImportHistory.objects.create(
            vendor=self.vendor,
            filename='pre_seeded.csv',
            inserted_count=5,
            updated_count=2,
            deleted_count=1,
            imported_count=7,
            user=self.user
        )
        
        # 3. Check vendor last import again
        response = self.client.get(self.import_url, {'vendor_code': 'VND-TEST-001'})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertTrue(data['has_history'])
        self.assertEqual(data['filename'], 'pre_seeded.csv')
        self.assertEqual(data['inserted'], 5)
        self.assertEqual(data['updated'], 2)
        self.assertEqual(data['deleted'], 1)
        self.assertIn('timestamp', data)

    def test_bulk_import_history_list_api(self):
        """Test the GET API that fetches the bulk import history logs list"""
        history_url = reverse('inventory:bulk_import_history')
        
        # Verify initially empty list
        response = self.client.get(history_url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(len(data['history']), 0)
        
        # Seed 2 history logs
        from inventory.models import BulkImportHistory
        BulkImportHistory.objects.create(
            vendor=self.vendor,
            filename='first_log.csv',
            inserted_count=10,
            imported_count=10,
            user=self.user
        )
        BulkImportHistory.objects.create(
            vendor=self.vendor,
            filename='second_log.csv',
            inserted_count=20,
            imported_count=20,
            user=self.user
        )
        
        # Verify history logs list contains pre-seeded items in descending order
        response = self.client.get(history_url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(len(data['history']), 2)
        self.assertEqual(data['history'][0]['filename'], 'second_log.csv')
        self.assertEqual(data['history'][0]['inserted'], 20)
        self.assertEqual(data['history'][1]['filename'], 'first_log.csv')
        self.assertEqual(data['history'][1]['inserted'], 10)

