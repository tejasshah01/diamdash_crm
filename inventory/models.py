from django.db import models
from django.contrib.auth.models import User
from contacts.models import Contact

class Diamond(models.Model):
    STATUS_CHOICES = [
        ('Available', 'Available'),
        ('AVAILABLE', 'AVAILABLE'),
        ('Notavailable', 'Notavailable'),
        ('Non-Certi', 'Non-Certi'),
        ('On Memo', 'On Memo'),
        ('Sold', 'Sold'),
        ('Hold', 'Hold'),
    ]
    
    # 2. Status (db column availability)
    status = models.CharField(db_column='availability', max_length=100, choices=STATUS_CHOICES, default='Available', null=True, blank=True)
    
    # 3. Stock id
    stock_id = models.CharField(max_length=100, null=True, blank=True, unique=True)
    
    # 4. Shape
    shape = models.CharField(max_length=100, null=True, blank=True)
    
    # 5. Ct (db column weight)
    ct = models.DecimalField(db_column='weight', max_digits=10, decimal_places=3, null=True, blank=True)
    
    # 6. Color
    color = models.CharField(max_length=100, null=True, blank=True)
    
    # 7. Clarity
    clarity = models.CharField(max_length=100, null=True, blank=True)
    
    # 8. Price per Rate (db column salerate)
    price_per_rate = models.DecimalField(db_column='salerate', max_digits=12, decimal_places=2, null=True, blank=True)
    
    # 9. Sale AMt (db column saleamt)
    sale_amt = models.DecimalField(db_column='saleamt', max_digits=15, decimal_places=2, null=True, blank=True)
    
    # 10. Lab
    lab = models.CharField(max_length=100, null=True, blank=True)
    
    # 11. Cert Number (db column report_no)
    cert_number = models.CharField(db_column='report_no', max_length=100, null=True, blank=True)
    
    # 12. CUT
    cut = models.CharField(max_length=100, null=True, blank=True)
    
    # 13. Polish
    polish = models.CharField(max_length=100, null=True, blank=True)
    
    # 14. Symm (db column symm)
    symm = models.CharField(max_length=100, null=True, blank=True)
    
    # 15. Measurements (db column measurement)
    measurements = models.CharField(db_column='measurement', max_length=100, null=True, blank=True)
    
    # 16. Ratio
    ratio = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True)
    
    # 16. Table (db column table_percent)
    table = models.DecimalField(db_column='table_percent', max_digits=5, decimal_places=2, null=True, blank=True)
    
    # 17. Depth (db column depth_percent)
    depth = models.DecimalField(db_column='depth_percent', max_digits=5, decimal_places=2, null=True, blank=True)
    
    # 18. Fluo (db column fluorescence_intensity)
    fluo = models.CharField(db_column='fluorescence_intensity', max_length=100, null=True, blank=True)
    
    # 19 Fluo color (db column fluorescence_color)
    fluo_color = models.CharField(db_column='fluorescence_color', max_length=100, null=True, blank=True)
    
    # 20. Girdle Thin
    girdle_thin = models.CharField(max_length=100, null=True, blank=True)
    
    # 21 Gridle Thik (db column girdle_thik)
    girdle_thick = models.CharField(db_column='girdle_thik', max_length=100, null=True, blank=True)
    
    # 22. Gridle% (db column girdle_percent)
    girdle_percent = models.CharField(db_column='girdle_percent', max_length=100, null=True, blank=True)
    
    # 23. Crown Height
    crown_height = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True)
    
    # 24 Crown Angle
    crown_angle = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True)
    
    # 25. Pavilion Angle (db column pavilion_angle)
    pavilion_angle = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True)
    
    # 26. Girdle Condition
    girdle_condition = models.CharField(max_length=100, null=True, blank=True)
    
    # 27. Culet Size
    culet_size = models.CharField(max_length=100, null=True, blank=True)
    
    # 28. Video Link (db column diamond_video_link)
    video_link = models.URLField(db_column='diamond_video_link', null=True, blank=True)
    
    # 29. Image Link (db column image_url)
    image_link = models.URLField(db_column='image_url', null=True, blank=True)
    
    # 30. AI Image Link (db column ai_image_url)
    ai_image_link = models.URLField(db_column='ai_image_url', null=True, blank=True)

    # Missing database columns mapped to model fields
    vendor_stock_id = models.CharField(max_length=100, null=True, blank=True)
    type = models.CharField(max_length=100, null=True, blank=True)
    length = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    width = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    height = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    pavilion_depth = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    location = models.CharField(max_length=255, null=True, blank=True)
    return_timeline = models.CharField(max_length=100, null=True, blank=True)
    delivery_day = models.CharField(db_column='delivery_day', max_length=255, null=True, blank=True)
    certfile_link = models.URLField(db_column='certfile_link', max_length=1000, null=True, blank=True)
    actual_shape = models.CharField(db_column='actual_shape', max_length=100, null=True, blank=True)
    original_color = models.CharField(db_column='original_color', max_length=100, null=True, blank=True)
    image_original_link = models.URLField(db_column='image_original_link', null=True, blank=True)
    sr_no = models.IntegerField(db_column='sr_no', null=True, blank=True)

    # Vendor relation (db column vendor_id mapping to code of Contact, no database constraint)
    vendor = models.ForeignKey(Contact, db_column='vendor_id', to_field='code', on_delete=models.SET_NULL, null=True, blank=True, db_constraint=False)
    
    # Extra columns to prevent breaking existing buyamt calculations
    buyrate = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    buyamt = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    created_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'diamonds'
        managed = False

    def __str__(self):
        return f"{self.stock_id or self.id} - {self.shape} {self.ct}ct"

class ShapeImage(models.Model):
    shape = models.CharField(max_length=100, unique=True)
    image_url = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    class Meta:
        db_table = 'shape_images'
        managed = False

    def __str__(self):
        return self.shape

class BulkImportHistory(models.Model):
    vendor = models.ForeignKey(Contact, db_column='vendor_id', to_field='code', on_delete=models.SET_NULL, null=True, blank=True, db_constraint=False)
    timestamp = models.DateTimeField(auto_now_add=True)
    filename = models.CharField(max_length=255)
    inserted_count = models.IntegerField(default=0)
    updated_count = models.IntegerField(default=0)
    deleted_count = models.IntegerField(default=0)
    skipped_count = models.IntegerField(default=0)
    imported_count = models.IntegerField(default=0)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        db_table = 'bulk_import_history'
        ordering = ['-timestamp', '-id']

    def __str__(self):
        return f"{self.vendor.name if self.vendor else 'Unknown'} - {self.timestamp.strftime('%Y-%m-%d %H:%M')}"
