from django.db import models
from django.conf import settings
from django.utils import timezone


class Customer(models.Model):  # FR-21
    name = models.CharField(max_length=200)
    nic = models.CharField(max_length=20, unique=True, verbose_name='NIC/ID')
    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    credit_limit = models.DecimalField(max_digits=12, decimal_places=2, default=0)  # FR-22
    installment_eligible = models.BooleanField(default=False)  # FR-22
    is_blocked = models.BooleanField(default=False)
    block_reason = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.nic})"

    @property
    def outstanding_balance(self):
        from apps.sales.models import InstallmentPayment, SaleInvoice
        paid = InstallmentPayment.objects.filter(
            schedule__invoice__customer=self
        ).aggregate(total=models.Sum('amount_paid'))['total'] or 0

        total_installment = SaleInvoice.objects.filter(
            customer=self,
            payment_type=SaleInvoice.PaymentType.INSTALLMENT
        ).aggregate(total=models.Sum('grand_total'))['total'] or 0

        return total_installment - paid

    @property
    def has_overdue(self):  # FR-24
        from apps.sales.models import InstallmentSchedule
        return InstallmentSchedule.objects.filter(
            invoice__customer=self,
            status=InstallmentSchedule.Status.OVERDUE
        ).exists()

    def check_and_block(self):  # FR-24
        if self.has_overdue:
            self.is_blocked = True
            self.block_reason = "Overdue installments pending"
            self.save()