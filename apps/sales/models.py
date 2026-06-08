from django.db import models
from django.conf import settings
from django.utils import timezone
from dateutil.relativedelta import relativedelta
from decimal import Decimal


class SaleInvoice(models.Model):  # FR-25
    class PaymentType(models.TextChoices):
        CASH = 'cash', 'Cash'
        CREDIT = 'credit', 'Credit'
        INSTALLMENT = 'installment', 'Installment'

    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        CONFIRMED = 'confirmed', 'Confirmed'
        PAID = 'paid', 'Paid'
        PARTIAL = 'partial', 'Partial'
        CANCELLED = 'cancelled', 'Cancelled'

    invoice_number = models.CharField(max_length=50, unique=True)
    customer = models.ForeignKey('customers.Customer', on_delete=models.PROTECT)
    payment_type = models.CharField(max_length=15, choices=PaymentType.choices)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.DRAFT)
    sale_date = models.DateTimeField(default=timezone.now)
    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    discount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    tax = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    grand_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"INV-{self.invoice_number}"

    def save(self, *args, **kwargs):
        if not self.invoice_number:
            last = SaleInvoice.objects.order_by('-id').first()
            self.invoice_number = f"{(last.id + 1 if last else 1):08d}"
        super().save(*args, **kwargs)

    def calculate_totals(self):
        self.subtotal = sum(item.total_price for item in self.items.all())
        self.grand_total = self.subtotal - self.discount + self.tax
        self.save()


class SaleInvoiceItem(models.Model):
    invoice = models.ForeignKey(SaleInvoice, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey('inventory.Product', on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    @property
    def total_price(self):
        return (self.quantity * self.unit_price) - self.discount


class InstallmentPlan(models.Model):  # FR-26
    class Frequency(models.TextChoices):
        WEEKLY = 'weekly', 'Weekly'
        BIWEEKLY = 'biweekly', 'Bi-Weekly'
        MONTHLY = 'monthly', 'Monthly'

    invoice = models.OneToOneField(SaleInvoice, on_delete=models.CASCADE, related_name='installment_plan')
    down_payment = models.DecimalField(max_digits=12, decimal_places=2)
    total_installments = models.PositiveIntegerField()
    frequency = models.CharField(max_length=10, choices=Frequency.choices, default=Frequency.MONTHLY)
    markup_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text="% markup")
    installment_amount = models.DecimalField(max_digits=12, decimal_places=2)
    total_payable = models.DecimalField(max_digits=14, decimal_places=2)
    start_date = models.DateField()
    set_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)

    def calculate_installment(self):
        principal = self.invoice.grand_total - self.down_payment
        markup = principal * (self.markup_rate / Decimal('100'))
        total_financed = principal + markup
        self.total_payable = self.down_payment + total_financed
        self.installment_amount = (total_financed / self.total_installments).quantize(Decimal('0.01'))
        return self.installment_amount

    def generate_schedule(self):  # FR-27
        """Auto-generate installment schedule"""
        self.calculate_installment()
        self.save()
        schedules = []
        current_date = self.start_date
        for i in range(1, self.total_installments + 1):
            schedules.append(InstallmentSchedule(
                plan=self,
                invoice=self.invoice,
                installment_number=i,
                due_date=current_date,
                amount_due=self.installment_amount,
            ))
            if self.frequency == self.Frequency.WEEKLY:
                current_date += relativedelta(weeks=1)
            elif self.frequency == self.Frequency.BIWEEKLY:
                current_date += relativedelta(weeks=2)
            else:
                current_date += relativedelta(months=1)
        InstallmentSchedule.objects.bulk_create(schedules)


class InstallmentSchedule(models.Model):  # FR-27
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        PARTIAL = 'partial', 'Partial'
        PAID = 'paid', 'Paid'
        OVERDUE = 'overdue', 'Overdue'

    plan = models.ForeignKey(InstallmentPlan, on_delete=models.CASCADE, related_name='schedules')
    invoice = models.ForeignKey(SaleInvoice, on_delete=models.CASCADE, related_name='installment_schedules')
    installment_number = models.PositiveIntegerField()
    due_date = models.DateField()
    amount_due = models.DecimalField(max_digits=12, decimal_places=2)
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)

    class Meta:
        ordering = ['installment_number']

    @property
    def remaining_balance(self):  # FR-29
        return self.amount_due - self.amount_paid

    def update_status(self):
        if self.amount_paid >= self.amount_due:
            self.status = self.Status.PAID
        elif self.amount_paid > 0:
            self.status = self.Status.PARTIAL
        elif self.due_date < timezone.now().date():
            self.status = self.Status.OVERDUE
        self.save()


class InstallmentPayment(models.Model):  # FR-28, FR-29
    schedule = models.ForeignKey(InstallmentSchedule, on_delete=models.CASCADE, related_name='payments')
    date_paid = models.DateTimeField(default=timezone.now)
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2)
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    payment_method = models.CharField(max_length=50, default='cash')
    notes = models.TextField(blank=True)

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Update schedule totals
        total_paid = self.schedule.payments.aggregate(
            total=models.Sum('amount_paid')
        )['total'] or Decimal('0')
        self.schedule.amount_paid = total_paid
        self.schedule.update_status()


class EarlySettlement(models.Model):  # FR-31
    invoice = models.OneToOneField(SaleInvoice, on_delete=models.CASCADE)
    settlement_date = models.DateField()
    total_outstanding = models.DecimalField(max_digits=14, decimal_places=2)
    discount_given = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    amount_paid = models.DecimalField(max_digits=14, decimal_places=2)
    processed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    notes = models.TextField(blank=True)