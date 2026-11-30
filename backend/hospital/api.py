# backend/hospital/api.py
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from tenants.models import ModuleCode
from tenants.services import is_module_enabled
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Department, EquipmentMaintenanceLog, MedicalEquipment, Vendor
from .serializers import (
    DepartmentSerializer,
    EquipmentMaintenanceLogSerializer,
    MedicalEquipmentSerializer,
    VendorSerializer,
)
from .services import (
    can_manage_hospital_admin,
    create_department,
    create_vendor,
    register_medical_equipment,
    schedule_or_complete_maintenance,
    set_equipment_status,
)


class HospitalAdminMixin:
    def get_tenant_id(self):
        tenant_id = getattr(self.request, "active_tenant_id", None) or getattr(self.request.user, "tenant_id", None)
        if not tenant_id:
            raise PermissionDenied("Tenant context is required.")
        if not (
            is_module_enabled(tenant_id, ModuleCode.HOSPITAL_IPD)
            or is_module_enabled(tenant_id, ModuleCode.IPD)
            or is_module_enabled(tenant_id, ModuleCode.CLINIC_OPD)
        ):
            raise PermissionDenied("Hospital administration module is not enabled for this organization.")
        return tenant_id


class DepartmentListCreateAPIView(HospitalAdminMixin, generics.ListCreateAPIView):
    serializer_class = DepartmentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Department.objects.filter(tenant_id=self.get_tenant_id())

    def perform_create(self, serializer):
        if not can_manage_hospital_admin(self.request.user):
            raise PermissionDenied("Hospital administration permission required.")
        try:
            dept = create_department(
                tenant_id=self.get_tenant_id(),
                name=serializer.validated_data["name"],
                code=serializer.validated_data.get("code"),
                description=serializer.validated_data.get("description", ""),
                head_of_department=serializer.validated_data.get("head_of_department"),
                branch_id=serializer.validated_data.get("branch_id"),
                actor=self.request.user,
                request=self.request,
            )
        except ValueError as exc:
            raise ValidationError({"detail": str(exc)})
        serializer.instance = dept


class VendorListCreateAPIView(HospitalAdminMixin, generics.ListCreateAPIView):
    serializer_class = VendorSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Vendor.objects.filter(tenant_id=self.get_tenant_id())

    def perform_create(self, serializer):
        if not can_manage_hospital_admin(self.request.user):
            raise PermissionDenied("Hospital administration permission required.")
        try:
            vendor = create_vendor(
                tenant_id=self.get_tenant_id(),
                name=serializer.validated_data["name"],
                code=serializer.validated_data.get("code"),
                contact_person=serializer.validated_data.get("contact_person", ""),
                phone_number=serializer.validated_data.get("phone_number", ""),
                email=serializer.validated_data.get("email", ""),
                gstin=serializer.validated_data.get("gstin", ""),
                address=serializer.validated_data.get("address", ""),
                branch_id=serializer.validated_data.get("branch_id"),
                actor=self.request.user,
                request=self.request,
            )
        except ValueError as exc:
            raise ValidationError({"detail": str(exc)})
        serializer.instance = vendor


class MedicalEquipmentListCreateAPIView(HospitalAdminMixin, generics.ListCreateAPIView):
    serializer_class = MedicalEquipmentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return MedicalEquipment.objects.filter(tenant_id=self.get_tenant_id()).select_related("department", "vendor")

    def perform_create(self, serializer):
        if not can_manage_hospital_admin(self.request.user):
            raise PermissionDenied("Hospital administration permission required.")
        try:
            equip = register_medical_equipment(
                tenant_id=self.get_tenant_id(),
                name=serializer.validated_data["name"],
                asset_tag=serializer.validated_data.get("asset_tag"),
                department=serializer.validated_data.get("department"),
                vendor=serializer.validated_data.get("vendor"),
                purchase_cost=serializer.validated_data.get("purchase_cost", Decimal("0.00")),
                amc_provider=serializer.validated_data.get("amc_provider", ""),
                amc_expires_on=serializer.validated_data.get("amc_expires_on"),
                branch_id=serializer.validated_data.get("branch_id"),
                actor=self.request.user,
                request=self.request,
            )
        except ValueError as exc:
            raise ValidationError({"detail": str(exc)})
        serializer.instance = equip


class EquipmentMaintenanceListCreateAPIView(HospitalAdminMixin, generics.ListCreateAPIView):
    serializer_class = EquipmentMaintenanceLogSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return EquipmentMaintenanceLog.objects.filter(tenant_id=self.get_tenant_id()).select_related("equipment")

    def perform_create(self, serializer):
        if not can_manage_hospital_admin(self.request.user):
            raise PermissionDenied("Hospital administration permission required.")
        try:
            log = schedule_or_complete_maintenance(
                tenant_id=self.get_tenant_id(),
                equipment=serializer.validated_data["equipment"],
                scheduled_date=serializer.validated_data.get("scheduled_date"),
                completed_date=serializer.validated_data.get("completed_date"),
                maintenance_type=serializer.validated_data.get("maintenance_type", "PREVENTIVE"),
                cost=serializer.validated_data.get("cost", Decimal("0.00")),
                notes=serializer.validated_data.get("notes", ""),
                status=serializer.validated_data.get("status", "SCHEDULED"),
                performed_by=self.request.user,
                request=self.request,
            )
        except ValueError as exc:
            raise ValidationError({"detail": str(exc)})
        serializer.instance = log

class EquipmentStatusAPIView(HospitalAdminMixin, APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, equipment_id):
        if not can_manage_hospital_admin(request.user):
            return Response({"detail": "Hospital administration permission required."}, status=status.HTTP_403_FORBIDDEN)
        tenant_id = self.get_tenant_id()
        try:
            equip = set_equipment_status(
                tenant_id=tenant_id,
                equipment_id=equipment_id,
                new_status=request.data.get("status", ""),
                reason=request.data.get("reason", ""),
                actor=request.user,
                request=request,
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(MedicalEquipmentSerializer(equip).data, status=status.HTTP_200_OK)