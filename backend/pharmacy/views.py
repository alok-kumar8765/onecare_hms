# backend/pharmacy/views.py

from datetime import date
from decimal import Decimal, InvalidOperation

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render

from tenants.models import ModuleCode
from tenants.services import is_module_enabled

from .models import MedicineBatch, PharmacySale
from .services import (
    add_medicine_and_batch,
    adjust_batch_stock,
    dispense_fefo_sale,
    export_pharmacy_sales_csv,
    list_expiring_batches,
    search_medicines,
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

    if not is_module_enabled(tenant_id, module_code):
        raise PermissionError(f"Module '{module_code}' is not enabled for this organization.")


@login_required
def pharmacy_dashboard_view(request):
    tenant_id = getattr(request.user, "tenant_id", None)
    branch_id = (
        getattr(request, "branch_id", None)
        or getattr(request.user, "primary_branch_id", None)
    )

    if tenant_id and not is_module_enabled(
        tenant_id,
        ModuleCode.PHARMACY,
    ):
        return render(
            request,
            "clinic/module_disabled.html",
            {"module_name": "Pharmacy & Inventory"},
        )

    feedback = None
    error = None

    # --------------------------------------------------
    # POST ACTIONS
    # --------------------------------------------------

    if request.method == "POST":
        if not tenant_id:
            error = (
                "No clinic or hospital organization (tenant) "
                "is linked to your account. Sign in with a "
                "tenant staff account or use a tenant-scoped "
                "account first."
            )
        else:
            action = request.POST.get("action")

            try:
                # ADD MEDICINE BATCH
                if action == "add_batch":
                    exp = date.fromisoformat(
                        (request.POST.get("expiry_date") or "").strip()
                    )
                    qty = int(request.POST.get("quantity") or 0)
                    mrp = Decimal((request.POST.get("mrp") or "0").strip())
                    gst = Decimal(
                        (request.POST.get("gst_rate_percent") or "12.00").strip()
                    )

                    med, batch = add_medicine_and_batch(
                        tenant_id=tenant_id,
                        branch_id=branch_id,
                        brand_name=(request.POST.get("brand_name") or "").strip(),
                        generic_name=(request.POST.get("generic_name") or "").strip(),
                        salt_composition=(
                            request.POST.get("salt_composition") or ""
                        ).strip(),
                        batch_number=(request.POST.get("batch_number") or "").strip(),
                        expiry_date=exp,
                        quantity=qty,
                        unit_price=mrp,
                        gst_rate_percent=gst,
                        is_controlled_drug=(
                            request.POST.get("is_controlled_drug") == "on"
                        ),
                        actor=request.user,
                        request=request,
                    )

                    feedback = (
                        f"Added batch {batch.batch_number} "
                        f"({qty} units) for {med.brand_name}."
                    )

                # DISPENSE SALE
                elif action == "dispense_sale":
                    med_id = (request.POST.get("medicine_id") or "").strip()
                    qty = int(request.POST.get("quantity") or 0)

                    sale = dispense_fefo_sale(
                        tenant_id=tenant_id,
                        branch_id=branch_id,
                        items_requested=[
                            {
                                "medicine_id": med_id,
                                "quantity": qty,
                            }
                        ],
                        customer_name=(
                            request.POST.get("customer_name") or ""
                        ).strip(),
                        actor=request.user,
                        request=request,
                    )

                    feedback = (
                        f"Dispensed invoice {sale.invoice_number} "
                        f"(Total ₹{sale.total_amount})."
                    )

                # ADJUST BATCH STOCK
                elif action == "adjust_batch_stock":
                    _assert_staff_action_allowed(
                        request.user,
                        tenant_id,
                        module_code=ModuleCode.PHARMACY,
                        allowed_roles={
                            "HOSPITAL_ADMIN",
                            "HOSPITAL_OWNER",
                            "PHARMACIST",
                        },
                    )

                    batch = adjust_batch_stock(
                        tenant_id=tenant_id,
                        batch_id=request.POST.get("batch_id"),
                        quantity_delta=request.POST.get("quantity_delta", 0),
                        reason=request.POST.get("reason") or "",
                        branch_id=branch_id or request.POST.get("branch_id"),
                        actor=request.user,
                        request=request,
                    )

                    batch_number = getattr(
                        batch,
                        "batch_number",
                        getattr(batch, "id", "Unknown"),
                    )
                    available_quantity = getattr(
                        batch,
                        "quantity_available",
                        getattr(batch, "quantity_on_hand", ""),
                    )

                    feedback = (
                        f"Adjusted batch {batch_number} "
                        f"to {available_quantity} units."
                    )

            except (ValueError, InvalidOperation, TypeError, PermissionError) as exc:
                error = str(exc)

    # --------------------------------------------------
    # MEDICINE SEARCH
    # --------------------------------------------------

    query = (request.GET.get("q") or "").strip()
    medicines = (
        search_medicines(
            tenant_id=tenant_id,
            query=query,
        )
        if tenant_id
        else []
    )

    # --------------------------------------------------
    # MEDICINE BATCHES
    # --------------------------------------------------

    batches = (
        MedicineBatch.objects.select_related("medicine")
        .filter(tenant_id=tenant_id)
        .order_by("expiry_date")[:50]
        if tenant_id
        else []
    )

    # --------------------------------------------------
    # EXPIRING BATCHES - NEXT 30 DAYS
    # --------------------------------------------------

    expiring_batches = (
        list_expiring_batches(
            tenant_id=tenant_id,
            within_days=30,
            branch_id=branch_id,
        )[:20]
        if tenant_id
        else []
    )

    # --------------------------------------------------
    # PHARMACY SALES
    # --------------------------------------------------

    sales = (
        PharmacySale.objects.filter(
            tenant_id=tenant_id
        )[:30]
        if tenant_id
        else []
    )

    # --------------------------------------------------
    # CSV EXPORT
    # --------------------------------------------------

    if request.GET.get("export") == "csv" and tenant_id:
        resp = HttpResponse(
            export_pharmacy_sales_csv(sales),
            content_type="text/csv",
        )
        resp["Content-Disposition"] = (
            'attachment; filename="pharmacy_sales.csv"'
        )
        return resp

    # --------------------------------------------------
    # DASHBOARD RENDER
    # --------------------------------------------------

    return render(
        request,
        "pharmacy/dashboard.html",
        {
            "medicines": medicines,
            "batches": batches,
            "sales": sales,
            "expiring_batches": expiring_batches,
            "query": query,
            "feedback": feedback,
            "error": error,
        },
    )