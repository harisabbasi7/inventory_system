from django.db import models
from django.conf import settings
from django.utils import timezone


class ReturnRequest(models.Model):  # FR-33
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        APPROVED = 'approved', 'Approved'
        REJECTED = 'rejected', 'Rejected'

    class RefundType(models.TextChoices):
        CASH = 'cash', 'Cash Refund'
        CREDIT = 'credit', 'Credit Adjustment'

    invoice = models.ForeignKey('sales.SaleInvoice', on_delete=models.PROTECT, related_name='returns')
    return_date = models.DateTimeField(default=timezone.now)
    reason = models.TextField()  # FR-36
    condition = models.CharField(max_length=200, help_text="Condition of returned goods")  # FR-36
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    refund_type = models.CharField(max_length=10, choices=RefundType.choices, default=RefundType.CASH)
    refund_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name='return_requests'
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='reviewed_returns'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-return_date']

    def __str__(self):
        return f"Return for {self.invoice.invoice_number}"


class ReturnItem(models.Model):
    return_request = models.ForeignKey(ReturnRequest, on_delete=models.CASCADE, related_name='items')
    sale_item = models.ForeignKey('sales.SaleInvoiceItem', on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    restock = models.BooleanField(default=True, help_text="Return to stock?")

    @property
    def refund_amount(self):
        return self.quantity * self.sale_item.unit_price