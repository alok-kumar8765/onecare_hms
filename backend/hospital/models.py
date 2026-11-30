from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from core.models import BranchScopedModel, TimeStampedModel


class EquipmentStatus(models.TextChoices):
    OPERATIONAL = "OPERATIONAL", "Operational"
    UNDER_MAINTENANCE = "UNDER_MAINTENANCE", "Under Maintenance"
    OUT_OF_SERVICE = "OUT_OF_SERVICE", "Out of Service"
    RETIRED = "RETIRED", "Retired"


class MaintenanceStatus(models.TextChoices):
    SCHEDULED = "SCHEDULED", "Scheduled"
    IN_PROGRESS = "IN_PROGRESS", "In Progress"
    COMPLETED = "COMPLETED", "Completed"
    CANCELLED = "CANCELLED", "Cancelled"


class Department(BranchScopedModel):
    name = models.CharField(max_length=140)
    code = models.CharField(max_length=32)
    description = models.TextField(blank=True)
    head_of_department = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="headed_departments",
    )
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["name"]
        unique_together = [("tenant_id", "code")]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class Vendor(BranchScopedModel):
    name = models.CharField(max_length=180)
    code = models.CharField(max_length=32)
    contact_person = models.CharField(max_length=120, blank=True)
    phone_number = models.CharField(max_length=24, blank=True)
    email = models.EmailField(blank=True)
    gstin = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["name"]
        unique_together = [("tenant_id", "code")]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class MedicalEquipment(BranchScopedModel):
    name = models.CharField(max_length=180)
    asset_tag = models.CharField(max_length=48, db_index=True)
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="equipment",
    )
    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="equipment",
    )
    manufacturer = models.CharField(max_length=140, blank=True)
    model_number = models.CharField(max_length=120, blank=True)
    serial_number = models.CharField(max_length=120, blank=True)
    purchase_date = models.DateField(null=True, blank=True)
    purchase_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    amc_provider = models.CharField(max_length=160, blank=True)
    amc_expires_on = models.DateField(null=True, blank=True, db_index=True)
    status = models.CharField(
        max_length=24,
        choices=EquipmentStatus.choices,
        default=EquipmentStatus.OPERATIONAL,
        db_index=True,
    )

    class Meta:
        ordering = ["asset_tag"]
        unique_together = [("tenant_id", "asset_tag")]

    def clean(self):
        if self.purchase_cost is not None and self.purchase_cost < Decimal("0.00"):
            raise ValidationError("Purchase cost cannot be negative.")
        if self.department_id and self.department.tenant_id != self.tenant_id:
            raise ValidationError("Department must belong to the same tenant.")
        if self.vendor_id and self.vendor.tenant_id != self.tenant_id:
            raise ValidationError("Vendor must belong to the same tenant.")

    def __str__(self) -> str:
        return f"{self.asset_tag} - {self.name}"


class EquipmentMaintenanceLog(BranchScopedModel):
    equipment = models.ForeignKey(
        MedicalEquipment,
        on_delete=models.CASCADE,
        related_name="maintenance_logs",
    )
    scheduled_date = models.DateField(default=timezone.localdate, db_index=True)
    completed_date = models.DateField(null=True, blank=True)
    maintenance_type = models.CharField(max_length=64, default="PREVENTIVE")
    cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    notes = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=MaintenanceStatus.choices,
        default=MaintenanceStatus.SCHEDULED,
        db_index=True,
    )
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="equipment_maintenance_logs",
    )

    class Meta:
        ordering = ["-scheduled_date", "-created_at"]