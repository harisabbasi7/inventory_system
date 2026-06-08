from django.contrib.auth.models import AbstractUser, Group
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = 'admin', 'Admin'
        MANAGER = 'manager', 'Manager'
        SALESPERSON = 'salesperson', 'Salesperson'
        CASHIER = 'cashier', 'Cashier'

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.SALESPERSON)
    is_active = models.BooleanField(default=True)
    phone = models.CharField(max_length=20, blank=True)
    created_by = models.ForeignKey(
        'self', null=True, blank=True,
        on_delete=models.SET_NULL,
        related_name='created_users'
    )

    class Meta:
        permissions = [
            ('can_manage_users', 'Can manage users'),
            ('can_view_reports', 'Can view reports'),
            ('can_approve_returns', 'Can approve returns'),
            ('can_set_installments', 'Can set installment terms'),
        ]

    def __str__(self):
        return f"{self.get_full_name()} ({self.role})"

    @property
    def is_admin(self):
        return self.role == self.Role.ADMIN

    @property
    def is_manager(self):
        return self.role in [self.Role.ADMIN, self.Role.MANAGER]


class AuditLog(models.Model):  # FR-04
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=255)
    model_name = models.CharField(max_length=100, blank=True)
    object_id = models.CharField(max_length=100, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    extra_data = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.user} - {self.action} at {self.timestamp}"