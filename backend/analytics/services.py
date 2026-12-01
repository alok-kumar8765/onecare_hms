from decimal import Decimal
from django.db.models import Sum
from django.utils import timezone
from billing.models import ExpenseEntry, Invoice, InvoiceStatus
from clinic.models import Appointment, OPDEncounter, Patient
from ipd.models import AdmissionStatus, Bed, BedStatus, IPDAdmission
from laboratory.models import LabOrder, LabOrderStatus
from pharmacy.models import MedicineBatch, PharmacySale


def build_tenant_analytics_summary(*, tenant_id, branch_id=None) -> dict:
    if not tenant_id:
        raise ValueError("Active tenant context is required.")

    today = timezone.localdate()
    month_start = today.replace(day=1)

    patients_qs = Patient.objects.filter(tenant_id=tenant_id)
    appointments_qs = Appointment.objects.filter(tenant_id=tenant_id, visit_date=today)
    encounters_qs = OPDEncounter.objects.filter(tenant_id=tenant_id, encounter_date__gte=month_start)
    invoices_qs = Invoice.objects.filter(tenant_id=tenant_id).exclude(status=InvoiceStatus.CANCELLED)
    expenses_qs = ExpenseEntry.objects.filter(tenant_id=tenant_id, expense_date__gte=month_start)
    sales_qs = PharmacySale.objects.filter(tenant_id=tenant_id, created_at__date__gte=month_start)
    lab_orders_qs = LabOrder.objects.filter(tenant_id=tenant_id)
    beds_qs = Bed.objects.filter(tenant_id=tenant_id)
    admissions_qs = IPDAdmission.objects.filter(tenant_id=tenant_id, status=AdmissionStatus.ADMITTED)
    batches_qs = MedicineBatch.objects.filter(tenant_id=tenant_id)

    if branch_id:
        patients_qs = patients_qs.filter(branch_id=branch_id)
        appointments_qs = appointments_qs.filter(branch_id=branch_id)
        encounters_qs = encounters_qs.filter(branch_id=branch_id)
        invoices_qs = invoices_qs.filter(branch_id=branch_id)
        expenses_qs = expenses_qs.filter(branch_id=branch_id)
        sales_qs = sales_qs.filter(branch_id=branch_id)
        lab_orders_qs = lab_orders_qs.filter(branch_id=branch_id)
        beds_qs = beds_qs.filter(branch_id=branch_id)
        admissions_qs = admissions_qs.filter(branch_id=branch_id)
        batches_qs = batches_qs.filter(branch_id=branch_id)

    billed_total = invoices_qs.aggregate(s=Sum("total_amount"))["s"] or Decimal("0.00")
    paid_total = invoices_qs.aggregate(s=Sum("paid_amount"))["s"] or Decimal("0.00")
    monthly_expenses = expenses_qs.aggregate(s=Sum("amount"))["s"] or Decimal("0.00")
    monthly_pharmacy_sales = sales_qs.aggregate(s=Sum("total_amount"))["s"] or Decimal("0.00")

    return {
        "tenant_id": str(tenant_id),
        "branch_id": str(branch_id) if branch_id else None,
        "as_of_date": today.isoformat(),
        "patients_total": patients_qs.count(),
        "today_appointments": appointments_qs.count(),
        "month_opd_encounters": encounters_qs.count(),
        "active_ipd_admissions": admissions_qs.count(),
        "available_beds": beds_qs.filter(status=BedStatus.AVAILABLE).count(),
        "total_beds": beds_qs.count(),
        "pending_lab_orders": lab_orders_qs.exclude(
            status__in=[LabOrderStatus.VERIFIED, LabOrderStatus.DELIVERED]
        ).count(),
        "expired_medicine_batches": batches_qs.filter(expiry_date__lte=today, quantity_on_hand__gt=0).count(),
        "billed_total": str(billed_total),
        "paid_total": str(paid_total),
        "monthly_expenses": str(monthly_expenses),
        "monthly_pharmacy_sales": str(monthly_pharmacy_sales),
    }