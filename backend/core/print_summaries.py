from decimal import Decimal, ROUND_HALF_UP
from billing.models import Invoice
from clinic.models import Prescription
from laboratory.models import LabOrder

from django.utils import timezone
from ipd.models import IPDAdmission
from ipd.services import compute_ipd_running_ledger


def _q(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)



def build_invoice_print_payload(*, tenant_id, invoice_id) -> dict:
    inv = (
        Invoice.objects.select_related("patient")
        .prefetch_related("items", "payments")
        .filter(id=invoice_id, tenant_id=tenant_id)
        .first()
    )
    if not inv:
        raise ValueError("Invoice not found in your organization.")

    paid = sum(
        (_q(Decimal(str(p.amount))) for p in inv.payments.all()),
        Decimal("0.00")
    )
    total = _q(Decimal(str(inv.total_amount)))

    return {
        "invoice_number": inv.invoice_number,
        "status": inv.status,
        "patient_name": inv.patient.full_name if inv.patient else (inv.customer_name or "Walk-in"),
        "subtotal": _q(Decimal(str(inv.subtotal_amount))),
        "gst_amount": _q(Decimal(str(inv.gst_amount))),
        "total_amount": total,
        "paid_amount": paid,
        "balance_due": max(Decimal("0.00"), _q(total - paid)),
        "items": [
            {
                "description": it.description,
                "hsn_sac_code": getattr(it, "hsn_sac_code", ""),
                "quantity": it.quantity,
                "line_total": _q(Decimal(str(it.line_total))),
            }
            for it in inv.items.all()
        ],
    }


def build_verified_lab_report_payload(*, tenant_id, order_id) -> dict:
    order = (
        LabOrder.objects.select_related("patient")
        .prefetch_related("items__test")
        .filter(id=order_id, tenant_id=tenant_id)
        .first()
    )
    if not order:
        raise ValueError("Lab order not found in your organization.")
    if getattr(order, "status", "") not in ("VERIFIED", "COMPLETED", "DELIVERED"):
        raise ValueError("Lab report is not verified yet and cannot be printed or released.")

    return {
        "order_number": order.order_number,
        "status": order.status,
        "patient_name": order.patient.full_name if order.patient else "",
        "results": [
            {
                "test_name": getattr(item.test, "name", str(item)),
                "result_value": getattr(item, "result_value", ""),
                "unit": getattr(item.test, "unit", ""),
                "reference_range": getattr(item.test, "reference_range", ""),
            }
            for item in order.items.all()
        ],
    }


def build_prescription_print_payload(*, tenant_id, prescription_id) -> dict:
    rx = (
        Prescription.objects.select_related("encounter__patient", "patient", "prescribed_by")
        .prefetch_related("items")
        .filter(id=prescription_id, tenant_id=tenant_id)
        .first()
    )
    if not rx:
        raise ValueError("Prescription not found in your organization.")

    patient = rx.patient or (rx.encounter.patient if rx.encounter else None)
    return {
        "prescription_id": str(rx.id),
        "patient_name": patient.full_name if patient else "",
        "allergies": getattr(patient, "allergies", "") if patient else "",
        "doctor_name": getattr(rx.prescribed_by, "get_full_name", lambda: "")() or getattr(rx.prescribed_by, "username", ""),
        "advice": getattr(rx, "advice", ""),
        "items": [
            {
                "medicine_name": getattr(it, "medicine_name", ""),
                "dosage": getattr(it, "dosage", ""),
                "frequency": getattr(it, "frequency", ""),
                "duration": getattr(it, "duration", ""),
                "quantity": getattr(it, "quantity", 1),
            }
            for it in rx.items.all()
        ],
    }


def build_discharge_summary_payload(*, tenant_id, admission_id) -> dict:
    adm = (
        IPDAdmission.objects.select_related("patient", "ward", "bed", "admitting_doctor")
        .prefetch_related("round_notes__recorded_by", "billing_items")
        .filter(id=admission_id, tenant_id=tenant_id)
        .first()
    )
    if not adm:
        raise ValueError("IPD admission not found in your organization.")

    ledger = compute_ipd_running_ledger(tenant_id=tenant_id, admission_id=adm.id)
    doctor_name = ""
    if adm.admitting_doctor:
        doctor_name = adm.admitting_doctor.get_full_name() or adm.admitting_doctor.username

    bed_released = bool(adm.bed and getattr(adm.bed, "status", "") != "OCCUPIED")

    return {
        "admission_number": adm.admission_number,
        "status": adm.status,
        "patient_id": str(adm.patient.id) if adm.patient else None,
        "patient_uhid": getattr(adm.patient, "uhid", "") if adm.patient else "",
        "patient_name": adm.patient.full_name if adm.patient else "",
        "allergies": getattr(adm.patient, "allergies", "") if adm.patient else "",
        "ward_name": adm.ward.name if adm.ward else "",
        "bed_number": adm.bed.bed_number if adm.bed else "",
        "bed_released": bed_released,
        "admitting_doctor": doctor_name,
        "admitted_at": adm.admitted_at.isoformat() if adm.admitted_at else None,
        "discharged_at": adm.discharged_at.isoformat() if adm.discharged_at else None,
        "admission_reason": adm.admission_reason,
        "discharge_summary": adm.discharge_summary,
        "round_notes": [
            {
                "vitals": rn.vitals,
                "clinical_notes": rn.clinical_notes,
                "treatment_plan": rn.treatment_plan,
                "recorded_by": (
                    rn.recorded_by.get_full_name() or rn.recorded_by.username
                ) if rn.recorded_by else "",
                "created_at": rn.created_at.isoformat() if getattr(rn, "created_at", None) else None,
            }
            for rn in adm.round_notes.all()
        ],
        "billing_items": [
            {
                "description": item.description,
                "quantity": item.quantity,
                "unit_rate": _q(Decimal(str(item.unit_rate))),
                "gst_rate_percent": _q(Decimal(str(item.gst_rate_percent))),
                "line_total": _q(Decimal(str(item.line_total))),
            }
            for item in adm.billing_items.all()
        ],
        "ledger": ledger,
        "subtotal_amount": _q(Decimal(str(adm.subtotal_amount))),
        "gst_amount": _q(Decimal(str(adm.gst_amount))),
        "total_amount": _q(Decimal(str(adm.total_amount))),
        "generated_at": timezone.now().isoformat(),
    }


def build_doctor_consolidated_patient_report(*, tenant_id, patient_id) -> dict:
    from clinic.models import Patient

    patient = Patient.objects.filter(id=patient_id, tenant_id=tenant_id).first()
    if not patient:
        raise ValueError("Patient not found in your organization.")

    encounters_data = []
    for enc in (
        patient.encounters.select_related("doctor")
        .prefetch_related("prescriptions__items", "prescriptions__prescribed_by")
        .order_by("-encounter_date", "-created_at")
    ):
        prescriptions_data = []
        for rx in enc.prescriptions.all():
            doc_label = ""
            if rx.prescribed_by:
                doc_label = rx.prescribed_by.get_full_name() or rx.prescribed_by.username
            prescriptions_data.append({
                "id": str(rx.id),
                "prescribed_by": doc_label,
                "advice": rx.advice,
                "items": [
                    {
                        "medicine_name": it.medicine_name,
                        "dosage": it.dosage,
                        "frequency": it.frequency,
                        "duration": it.duration,
                        "instructions": it.instructions,
                    }
                    for it in rx.items.all()
                ],
            })

        enc_doc = ""
        if enc.doctor:
            enc_doc = enc.doctor.get_full_name() or enc.doctor.username

        encounters_data.append({
            "id": str(enc.id),
            "encounter_date": enc.encounter_date.isoformat() if enc.encounter_date else None,
            "doctor": enc_doc,
            "chief_complaint": enc.chief_complaint,
            "vitals_summary": enc.vitals_summary,
            "clinical_notes": enc.clinical_notes,
            "diagnosis": enc.diagnosis,
            "follow_up_date": enc.follow_up_date.isoformat() if enc.follow_up_date else None,
            "prescriptions": prescriptions_data,
        })

    ipd_data = []
    for adm in (
        patient.ipd_admissions.select_related("ward", "bed", "admitting_doctor")
        .prefetch_related("round_notes")
        .order_by("-admitted_at")
    ):
        adm_doc = ""
        if adm.admitting_doctor:
            adm_doc = adm.admitting_doctor.get_full_name() or adm.admitting_doctor.username
        ipd_data.append({
            "admission_number": adm.admission_number,
            "status": adm.status,
            "ward_name": adm.ward.name if adm.ward else "",
            "bed_number": adm.bed.bed_number if adm.bed else "",
            "admitting_doctor": adm_doc,
            "admitted_at": adm.admitted_at.isoformat() if adm.admitted_at else None,
            "discharged_at": adm.discharged_at.isoformat() if adm.discharged_at else None,
            "admission_reason": adm.admission_reason,
            "discharge_summary": adm.discharge_summary,
            "round_notes": [
                {
                    "vitals": rn.vitals,
                    "clinical_notes": rn.clinical_notes,
                    "treatment_plan": rn.treatment_plan,
                }
                for rn in adm.round_notes.all()
            ],
        })

    lab_data = []
    for order in (
        patient.lab_orders.select_related("ordered_by")
        .prefetch_related("items__test")
        .order_by("-created_at")
    ):
        lab_data.append({
            "order_number": order.order_number,
            "status": order.status,
            "delivered_at": order.delivered_at.isoformat() if order.delivered_at else None,
            "notes": order.notes,
            "items": [
                {
                    "test_code": getattr(item.test, "code", ""),
                    "test_name": getattr(item.test, "name", str(item)),
                    "unit": getattr(item.test, "unit", ""),
                    "reference_range": getattr(item.test, "reference_range", ""),
                }
                for item in order.items.all()
            ],
        })

    return {
        "patient_id": str(patient.id),
        "uhid": patient.uhid,
        "full_name": patient.full_name,
        "gender": patient.gender,
        "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
        "blood_group": patient.blood_group,
        "allergies": patient.allergies,
        "opd_encounters": encounters_data,
        "ipd_admissions": ipd_data,
        "lab_orders": lab_data,
        "generated_at": timezone.now().isoformat(),
    }