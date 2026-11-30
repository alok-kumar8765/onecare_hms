# backend/hospital/serializers.py
from rest_framework import serializers
from .models import Department, EquipmentMaintenanceLog, MedicalEquipment, Vendor


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["id", "tenant_id", "branch_id", "name", "code", "description", "head_of_department", "is_active"]
        read_only_fields = ["id", "tenant_id"]


class VendorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Vendor
        fields = ["id", "tenant_id", "branch_id", "name", "code", "contact_person", "phone_number", "email", "gstin", "is_active"]
        read_only_fields = ["id", "tenant_id"]


class MedicalEquipmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = MedicalEquipment
        fields = [
            "id",
            "tenant_id",
            "branch_id",
            "name",
            "asset_tag",
            "department",
            "vendor",
            "purchase_cost",
            "amc_provider",
            "amc_expires_on",
            "status",
        ]
        read_only_fields = ["id", "tenant_id"]


class EquipmentMaintenanceLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = EquipmentMaintenanceLog
        fields = [
            "id",
            "tenant_id",
            "branch_id",
            "equipment",
            "scheduled_date",
            "completed_date",
            "maintenance_type",
            "cost",
            "notes",
            "status",
        ]
        read_only_fields = ["id", "tenant_id"]