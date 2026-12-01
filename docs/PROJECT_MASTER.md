# OneCare HMS — Project Master

- **Product:** OneCare HMS (Modular Multi-Tenant Healthcare Management ERP)
- **Author & Maintainer:** Alok Kumar Kaushal (`@alok-kumar8765`)
- **Primary Market:** India (INR currency, UHID patient identification, HSN/SAC line-item codes, GST calculation & CSV return exports, ABDM/DPDP-ready data isolation)
- **Supported Deployment Presets (`DeploymentPreset`):**
  1. `FULL_HOSPITAL` — Full Hospital Management (OPD, IPD, Wards/Beds, Pharmacy, Laboratory, Billing, HR, Hospital Assets)
  2. `STANDALONE_CLINIC` — Standalone Clinic Management
  3. `CLINIC_LAB` — Clinic + Laboratory
  4. `CLINIC_PHARMACY` — Clinic + Pharmacy
  5. `STANDALONE_PHARMACY` — Standalone Pharmacy
  6. `STANDALONE_LABORATORY` — Standalone Laboratory
- **Backend & Web Stack:**
  - Python `3.9.13+`, Django `4.2.30`, Django REST Framework
  - Server-rendered Jinja2 templates (`backend/jinja2/`) with Tailwind CSS & Alpine.js
  - Settings split into `config.settings.base`, `config.settings.dev`, and `config.settings.prod`
- **Implemented Django Apps (`backend/`):**
  - `accounts` — Custom `User`, `UserRole` RBAC, login lockout, TOTP 2FA + lockout, new-device detection/approval, WhatsApp OTP (single-use, 5-attempt lockout)
  - `tenants` — `Tenant`, `Branch`, `ModuleEntitlement`, `PlatformAnnouncement`, Setup Wizard (`/tenants/setup-wizard/`), Super Admin console
  - `licensing` — 7-day automatic trial (`installation_id`), anti-tamper monotonic clock rollback guard, `LicenseEnforcementMiddleware` (Patient-Data-Safe Restricted Mode), HMAC-SHA256 1-year signed license activation (`tools/generate_license_key.py`)
  - `core` — Immutable `AuditLog`, tenant/branch scoping helpers, allergy checks, linked workflows (`core/linked_workflows.py`), HTML print payload builders (`core/print_summaries.py`), `backup_hms` management command + SHA-256 verification/restore, locked developer footer (`core/branding.py`)
  - `clinic` — `Patient` (`(tenant_id, uhid)` unique), duplicate detection, branch alignment, Appointments, Encounters, Prescriptions, period-filtered reporting
  - `billing` — GST Invoices, `InvoiceLineItem` (`hsn_sac_code`), partial/full payments with overpayment guard, `cancel_invoice` (blocks paid invoices), GST return summary & CSV export, HTML print view
  - `pharmacy` — `Medicine`, `MedicineBatch`, atomic FEFO dispensing (`dispense_fefo_sale`), patient allergy blocking/override, `adjust_batch_stock`, 30-day expiring batch alerts (`list_expiring_batches`), sales CSV export
  - `laboratory` — `LabTest`, `LabOrder`, `LabSample` barcode tracking, result entry, verification gate (`verify_lab_order`), report delivery, `reject_lab_order`, verified report print view, lab-to-invoice conversion
  - `ipd` — `Ward`, `Bed`, pessimistic row-locked admissions (`select_for_update`), bed transfers, running ledger, safe discharge (`release_admission_bed_and_guard_discharge`)
  - `hospital` — `Department`, `Vendor` (GSTIN), `MedicalEquipment`, maintenance logs, `set_equipment_status`, 30-day AMC expiry alerts (`list_amc_expiring_equipment`)
  - `hr` — `StaffProfile`, `ShiftTemplate`, `DutyRoster`, `AttendanceRecord`, `LeaveRequest`, `PayrollRun` (`finalize_payroll_run`, `mark_payroll_run_paid`)
- **Placeholder / Unimplemented App Stubs:**
  - `analytics` — `models.py`/`views.py` exist; `api.py`, `serializers.py`, `services.py`, `urls.py` are currently 0-byte stubs
  - `integrations` — All module files (`ai.py`, `payments.py`, `notifications.py`, `storage_backup.py`, etc.) are currently 0-byte stubs (mock providers live in respective domain services)
- **Current Phase:** Phase 10 — Documentation Consolidation, CI/CD Automation, Docker/Nginx Production Infrastructure & Clinical Discharge/Doctor Consolidated Reports
- **Verified Baseline:** 68 automated tests passing via `pytest`