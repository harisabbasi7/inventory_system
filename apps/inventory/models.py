# apps/inventory/models.py
from django.db import models
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.core.validators import MinValueValidator, MaxValueValidator
from decimal import Decimal

User = get_user_model()


class Category(models.Model):
    """Product categories"""
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    parent = models.ForeignKey(
        'self', 
        on_delete=models.CASCADE, 
        null=True, 
        blank=True,
        related_name='subcategories'
    )
    icon = models.CharField(max_length=50, blank=True, help_text="Font Awesome icon class")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "Categories"
        ordering = ['name']

    def __str__(self):
        if self.parent:
            return f"{self.parent.name} > {self.name}"
        return self.name

    def get_absolute_url(self):
        return reverse('inventory:category_detail', args=[self.pk])


class Product(models.Model):
    """Main product model"""
    UNIT_CHOICES = [
        ('pcs', 'Pieces'),
        ('kg', 'Kilogram'),
        ('g', 'Gram'),
        ('l', 'Liter'),
        ('ml', 'Milliliter'),
        ('box', 'Box'),
        ('pack', 'Pack'),
        ('set', 'Set'),
    ]

    # Basic Information
    name = models.CharField(max_length=200)
    sku = models.CharField(max_length=50, unique=True, help_text="Stock Keeping Unit")
    barcode = models.CharField(max_length=100, unique=True, blank=True, null=True)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    brand = models.CharField(max_length=100, blank=True)
    
    # Description
    description = models.TextField(blank=True)
    specifications = models.JSONField(default=dict, blank=True, help_text="Product specifications in JSON format")
    
    # Pricing
    purchase_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    selling_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    wholesale_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    
    # Stock Information
    quantity = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    minimum_stock = models.IntegerField(default=5, help_text="Alert when stock falls below this level")
    maximum_stock = models.IntegerField(default=100, help_text="Maximum stock capacity")
    unit = models.CharField(max_length=10, choices=UNIT_CHOICES, default='pcs')
    location = models.CharField(max_length=100, blank=True, help_text="Warehouse location/rack number")
    
    # Images
    image = models.ImageField(upload_to='products/', blank=True, null=True)
    
    # Status
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='products_created')

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['sku']),
            models.Index(fields=['barcode']),
            models.Index(fields=['name']),
            models.Index(fields=['category']),
        ]

    def __str__(self):
        return f"{self.name} ({self.sku})"

    def get_absolute_url(self):
        return reverse('inventory:product_detail', args=[self.pk])

    @property
    def stock_value(self):
        """Calculate total stock value"""
        return self.quantity * self.purchase_price

    @property
    def profit_margin(self):
        """Calculate profit margin percentage"""
        if self.purchase_price > 0:
            return ((self.selling_price - self.purchase_price) / self.purchase_price) * 100
        return 0

    @property
    def is_low_stock(self):
        """Check if product is low on stock"""
        return self.quantity <= self.minimum_stock

    @property
    def is_out_of_stock(self):
        """Check if product is out of stock"""
        return self.quantity == 0

    @property
    def status(self):
        """Get product status"""
        if self.is_out_of_stock:
            return 'out_of_stock'
        elif self.is_low_stock:
            return 'low_stock'
        return 'in_stock'


class StockMovement(models.Model):
    """Track all stock movements"""
    MOVEMENT_TYPES = [
        ('purchase', 'Purchase Order'),
        ('sale', 'Sale'),
        ('return', 'Customer Return'),
        ('adjustment', 'Stock Adjustment'),
        ('transfer', 'Stock Transfer'),
        ('damage', 'Damaged/Lost'),
    ]
    
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='stock_movements')
    movement_type = models.CharField(max_length=20, choices=MOVEMENT_TYPES)
    quantity = models.IntegerField()
    previous_quantity = models.IntegerField(default=0)
    new_quantity = models.IntegerField(default=0)
    reference_id = models.CharField(max_length=100, blank=True, help_text="Reference to sale/purchase order")
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['product', '-created_at']),
            models.Index(fields=['movement_type']),
        ]

    def __str__(self):
        return f"{self.movement_type}: {self.product.name} ({self.quantity})"

    def save(self, *args, **kwargs):
        """Auto-calculate previous and new quantities"""
        if not self.pk:  # New movement
            self.previous_quantity = self.product.quantity
            if self.movement_type == 'purchase':
                self.new_quantity = self.product.quantity + self.quantity
            elif self.movement_type in ['sale', 'damage']:
                self.new_quantity = self.product.quantity - self.quantity
            else:
                self.new_quantity = self.quantity  # For adjustments
            
            # Update product quantity
            self.product.quantity = self.new_quantity
            self.product.save()
        super().save(*args, **kwargs)


class LowStockAlert(models.Model):
    """Track low stock alerts"""
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='alerts')
    alert_sent = models.BooleanField(default=False)
    alert_sent_at = models.DateTimeField(null=True, blank=True)
    acknowledged = models.BooleanField(default=False)
    acknowledged_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-alert_sent_at']

    def __str__(self):
        return f"Alert: {self.product.name} - Stock: {self.product.quantity}"