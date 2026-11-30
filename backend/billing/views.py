
# backend/billing/views.py

import csv

from decimal import Decimal, InvalidOperation

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render

from core.print_summaries import build_invoice_print_payload
from clinic.models import Patient
from tenants.models import ModuleCode
from tenants.services import is_module_enabled

from .models import ExpenseEntry, Invoice, PaymentMethod

from .services import (
    create_invoice_with_items,
    export_invoices_csv,
    record_expense,
    record_invoice_payment,
    summarize_finance,
    build_gst_return_summary,
    cancel_invoice,
)

def _assert_staff_action_allowed(user, tenant_id, *, module_code: str, allowed_roles: set):
    if not user or not getattr(user, "is_authenticated", False):
        raise PermissionError("Authentication is required.")
    if not tenant_id:
        raise ValueError("Active tenant context is required.")

    user_tenant_id = getattr(user, "tenant_id", None)
    is_superuser = bool(getattr(user, "is_superuser", False))
    if not is_superuser and str(user_tenant_id) != str(tenant_id):
        raise PermissionError("Cross-tenant action is not permitted.")

    role_val = (getattr(user, "role", "") or "").upper()
    if not is_superuser and allowed_roles and role_val not in allowed_roles:
        raise PermissionError("You do not have permission to perform this action.")

    try:
        from licensing.services import is_module_enabled

        if not is_module_enabled(tenant_id=tenant_id, module_code=module_code):
            raise PermissionError(f"Module '{module_code}' is not enabled for this organization.")
    except ImportError:
        pass

@login_required
def billing_dashboard_view(request):

    tenant_id = getattr(request.user, "tenant_id", None)

    if tenant_id and not is_module_enabled(
        tenant_id,
        ModuleCode.BILLING,
    ):
        return render(
            request,
            "clinic/module_disabled.html",
            {"module_name": "Billing & Finance"},
        )

    feedback = None
    error = None

    if request.method == "POST" and not tenant_id:
        error = (
            "No clinic or hospital organization (tenant) is linked to your account. "
            "Sign in with a tenant staff account or use a tenant-scoped account first."
        )

    if request.method == "POST" and tenant_id:

        action = request.POST.get("action")

        try:

            if action == "create_invoice":

                patient = Patient.objects.filter(
                    id=request.POST.get("patient_id"),
                    tenant_id=tenant_id,
                ).first()

                inv = create_invoice_with_items(
                    tenant_id=tenant_id,
                    patient=patient,
                    customer_name=request.POST.get("customer_name") or "",
                    discount_amount=Decimal(
                        (request.POST.get("discount_amount") or "0.00").strip()
                    ),
                    branch_id=getattr(
                        request.user,
                        "primary_branch_id",
                        None,
                    ),
                    items=[
                        {
                            "description": (
                                request.POST.get("description") or ""
                            ).strip(),
                            "category": (
                                request.POST.get("category") or "OPD"
                            ),
                            "quantity": int(
                                request.POST.get("quantity") or 1
                            ),
                            "unit_price": Decimal(
                                (
                                    request.POST.get("unit_price")
                                    or "0.00"
                                ).strip()
                            ),
                            "gst_rate_percent": Decimal(
                                (
                                    request.POST.get("gst_rate_percent")
                                    or "0.00"
                                ).strip()
                            ),
                        }
                    ],
                    actor=request.user,
                    request=request,
                )

                feedback = (
                    f"Created Invoice {inv.invoice_number} "
                    f"(Total ₹{inv.total_amount})."
                )

            elif action == "record_payment":

                txn = record_invoice_payment(
                    tenant_id=tenant_id,
                    invoice_id=request.POST.get("invoice_id"),
                    amount=Decimal(
                        (
                            request.POST.get("amount")
                            or "0.00"
                        ).strip()
                    ),
                    method=(
                        request.POST.get("method")
                        or PaymentMethod.UPI
                    ),
                    reference_no=(
                        request.POST.get("reference_no") or ""
                    ),
                    actor=request.user,
                    request=request,
                )

                feedback = (
                    f"Recorded ₹{txn.amount} ({txn.method}) "
                    f"for {txn.invoice.invoice_number}."
                )

            elif action == "record_expense":

                exp = record_expense(
                    tenant_id=tenant_id,
                    title=request.POST.get("title") or "",
                    amount=Decimal(
                        (
                            request.POST.get("amount")
                            or "0.00"
                        ).strip()
                    ),
                    category=(
                        request.POST.get("category")
                        or "OPERATIONAL"
                    ),
                    vendor_name=(
                        request.POST.get("vendor_name") or ""
                    ),
                    branch_id=getattr(
                        request.user,
                        "primary_branch_id",
                        None,
                    ),
                    actor=request.user,
                    request=request,
                )

                feedback = (
                    f"Logged expense '{exp.title}' "
                    f"(₹{exp.amount})."
                )
            # _assert_staff_action_allowed(
            #     request.user,
            #     tenant_id,
            #     module_code="billing",
            #     allowed_roles={"HOSPITAL_ADMIN", "BILLING_STAFF", "ACCOUNTANT", "ADMIN"},
            # )
            
            elif action == "cancel_invoice":
                _assert_staff_action_allowed(
                request.user,
                tenant_id,
                module_code="billing",
                allowed_roles={
                    "HOSPITAL_ADMIN",
                    "HOSPITAL_OWNER",
                    "ACCOUNTANT",
                },
            )
                invoice = cancel_invoice(
                    tenant_id=tenant_id,
                    invoice_id=request.POST.get("invoice_id"),
                    reason=request.POST.get("reason") or "",
                    actor=request.user,
                    request=request,
                )

                invoice_number = getattr(
                    invoice,
                    "invoice_number",
                    getattr(invoice, "id", "Unknown"),
                )

                feedback = (
                    f"Cancelled invoice {invoice_number}."
                )

        except (ValueError, InvalidOperation, TypeError) as exc:
            error = str(exc)

    # --------------------------------------------------
    # GST RETURN SUMMARY + CSV EXPORT
    # --------------------------------------------------

    gst_return = (
        build_gst_return_summary(tenant_id=tenant_id)
        if tenant_id
        else {
            "gstr_3b_by_rate": [],
            "gstr_1_hsn_summary": [],
        }
    )

    if tenant_id and request.GET.get("export") == "gst_return_csv":

        response = HttpResponse(
            content_type="text/csv"
        )

        response["Content-Disposition"] = (
            'attachment; filename="gst_return_summary.csv"'
        )

        writer = csv.writer(response)

        writer.writerow([
            "Section",
            "Rate_or_HSN",
            "Count_or_Qty",
            "Taxable_Value",
            "CGST",
            "SGST",
            "Total_Tax_or_Value",
        ])

        for row in gst_return["gstr_3b_by_rate"]:

            writer.writerow([
                "GSTR-3B Rate",
                f"{row['gst_rate_percent']}%",
                row["invoice_count"],
                row["taxable_value"],
                row["cgst"],
                row["sgst"],
                row["total_tax"],
            ])

        for row in gst_return["gstr_1_hsn_summary"]:

            writer.writerow([
                "GSTR-1 HSN/SAC",
                row["hsn_sac_code"],
                row["quantity"],
                row["taxable_value"],
                row["cgst"],
                row["sgst"],
                row["total_value"],
            ])

        return response

    # --------------------------------------------------
    # EXISTING INVOICE DATA + CSV EXPORT
    # --------------------------------------------------

    invoices = (
        Invoice.objects.prefetch_related("payments")
        .filter(tenant_id=tenant_id)[:40]
        if tenant_id
        else []
    )

    if request.GET.get("export") == "csv" and tenant_id:

        resp = HttpResponse(
            export_invoices_csv(invoices),
            content_type="text/csv",
        )

        resp["Content-Disposition"] = (
            'attachment; filename="billing_invoices.csv"'
        )

        return resp

    # --------------------------------------------------
    # EXPENSES + PATIENTS
    # --------------------------------------------------

    expenses = (
        ExpenseEntry.objects.filter(
            tenant_id=tenant_id
        )[:30]
        if tenant_id
        else []
    )

    patients = (
        Patient.objects.filter(
            tenant_id=tenant_id
        )[:50]
        if tenant_id
        else []
    )

    # --------------------------------------------------
    # FINANCIAL SUMMARY
    # --------------------------------------------------

    summary = (
        summarize_finance(tenant_id=tenant_id)
        if tenant_id
        else {
            "total_invoiced": Decimal("0.00"),
            "total_collected": Decimal("0.00"),
            "pending_receivables": Decimal("0.00"),
            "total_expenses": Decimal("0.00"),
            "net_cashflow": Decimal("0.00"),
        }
    )

    # --------------------------------------------------
    # DASHBOARD RENDER
    # --------------------------------------------------

    return render(
        request,
        "billing/dashboard.html",
        {
            "invoices": invoices,
            "expenses": expenses,
            "patients": patients,
            "summary": summary,
            "payment_methods": PaymentMethod.choices,
            "feedback": feedback,
            "error": error,

            # GST return context
            "gst_return": gst_return,
        },
    )


@login_required
def invoice_print_view(request, invoice_id):

    tenant_id = getattr(
        request.user,
        "tenant_id",
        None,
    )

    if not tenant_id:
        return JsonResponse(
            {"detail": "No tenant context found."},
            status=403,
        )

    try:

        payload = build_invoice_print_payload(
            tenant_id=tenant_id,
            invoice_id=invoice_id,
        )

    except ValueError as exc:

        return JsonResponse(
            {"detail": str(exc)},
            status=404,
        )

    if request.GET.get("format") == "json":

        return JsonResponse(
            payload,
            json_dumps_params={"default": str},
        )

    return render(
        request,
        "billing/invoice_print.html",
        {"doc": payload},
    )
