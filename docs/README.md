# 🏥 OneCare HMS ERP — Multi-Tenant Hospital & Clinic Management System

[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-4.2-092E20?style=for-the-badge&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Django REST Framework](https://img.shields.io/badge/DRF-API%20Ready-A30000?style=for-the-badge&logo=django&logoColor=white)](https://www.django-rest-framework.org/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-UI-38B2AC?style=for-the-badge&logo=tailwind-css&logoColor=white)](https://tailwindcss.com/)
[![Pytest](https://img.shields.io/badge/Tests-68%20Passing-2EA44F?style=for-the-badge&logo=pytest&logoColor=white)](https://docs.pytest.org/)
[![Compliance](https://img.shields.io/badge/Compliance-Indian%20GST%20%26%20UHID-FF9933?style=for-the-badge)](#features)
[![GitHub](https://img.shields.io/badge/GitHub-alok--kumar8765-181717?style=for-the-badge&logo=github)](https://github.com/alok-kumar8765)

> **OneCare HMS ERP** is an enterprise-grade, multi-tenant, branch-scoped Hospital & Clinic Management System built with Django, Django REST Framework, Jinja2/Django Templates, and Tailwind CSS—tailored for Indian healthcare workflows, GST billing compliance, modular licensing, and strict tenant/role isolation.

---

## 📑 Table of Contents

1. [Purpose & Use Cases](#-purpose--use-cases)
2. [Core Features & Completed Modules](#-core-features--completed-modules)
3. [System Requirements](#-system-requirements)
4. [Installation & Environment Setup](#-installation--environment-setup)
5. [Database Migrations & Initial Setup Commands](#-database-migrations--initial-setup-commands)
6. [Running the Application & Test Suite](#-running-the-application--test-suite)
7. [Data Flow Diagram (DFD)](#-data-flow-diagram-dfd)
8. [Entity-Relationship (ER) Diagram](#-entity-relationship-er-diagram)
9. [Project File Structure](#-project-file-structure)
10. [Pros & Cons](#-pros--cons)
11. [Known Bugs, Vulnerabilities & Security Hardening](#-known-bugs-vulnerabilities--security-hardening)
12. [Current Limitations](#-current-limitations)
13. [Future Roadmap & Planned Updates](#-future-roadmap--planned-updates)
14. [Contributing](#-contributing)
15. [Acknowledgements & Support](#-acknowledgements--support)

---

## 🎯 Purpose & Use Cases

Healthcare institutions—ranging from standalone outpatient clinics to multi-branch specialty hospitals—require an integrated ERP that eliminates data silos between front-desk registration, clinical consultations, diagnostics, pharmacy inventory, inpatient wards, HR payroll, and GST-compliant accounting.

**OneCare HMS ERP** is engineered to solve:
* **Strict Multi-Tenancy & Branch Scoping:** Host multiple independent clinics or hospital groups on a single deployment while isolating every patient, invoice, batch, lab order, and staff record by `tenant_id` and `branch_id`.
* **Indian Healthcare & Tax Compliance:** Built-in tenant-unique **UHID** generation, **HSN/SAC** line-item codes, **GST calculation & CSV return exports**, and patient allergy safety checks prior to medication dispensing.
* **Commercial SaaS & On-Premise Licensing:** Supports 7-day trial onboarding, signed 1-year installation-bound licenses, clock-rollback tamper detection, restricted read-only mode on expiry, and dynamic per-tenant module entitlements without code redeployment.

---

## ✨ Core Features & Completed Modules

### 1. Multi-Tenancy, Onboarding & Licensing (`tenants`, `licensing`, `core`)
* **Tenant Provisioning & Setup Wizard:** Automated creation of organizations, main/secondary branches, deployment presets (`STANDALONE_CLINIC`, `FULL_HOSPITAL`), and initial administrator accounts.
* **Module Entitlements:** Per-tenant activation/deactivation of `CLINIC`, `BILLING`, `PHARMACY`, `LABORATORY`, `IPD`, `HR`, and `HOSPITAL` modules.
* **Trial & Cryptographic License Enforcement:** Automatic 7-day trial initialization, signed license verification bound to installation ID, clock-rollback detection, and automatic restricted mode (blocks state-changing writes while preserving read/renewal access).
* **Backup & Restore Engine:** CLI/service utilities to create, checksum-verify, rotate, and restore isolated SQLite/database backups with tamper detection.
* **Audit Logging & Linked Workflows:** Cross-module conversion pipelines (OPD/Lab/IPD/Pharmacy $\rightarrow$ GST Billing Invoices) and immutable audit trails.

### 2. Accounts & Security (`accounts`)
* **Role-Based Access Control (RBAC):** Granular roles (`HOSPITAL_ADMIN`, `HOSPITAL_OWNER`, `DOCTOR`, `NURSE`, `PHARMACIST`, `LAB_TECHNICIAN`, `LAB_MANAGER`, `ACCOUNTANT`, `BILLING_STAFF`, `HR_MANAGER`, `PATIENT`).
* **Authentication Hardening:** Brute-force login lockout, TOTP 2FA with lockout protection, new-device detection & approval alerts, and single-use WhatsApp OTP verification (rate-limited after 5 failed attempts).
* **Unified View Action Guard (`_assert_staff_action_allowed`):** Enforces authentication, active tenant matching, role authorization, and module entitlement checks before executing state-changing `POST` actions.

### 3. Outpatient Clinic & EMR (`clinic`)
* **Patient Registration & UHID:** Enforces `(tenant_id, uhid)` uniqueness, duplicate patient detection, branch alignment validation, and allergy notes.
* **Appointments, Encounters & Prescriptions:** End-to-end OPD consultation tracking, clinical notes, e-prescriptions, and period-filtered reporting.

### 4. Billing & Indian GST Compliance (`billing`)
* **Atomic Invoice Creation & Line Items:** Supports `HSN/SAC` codes, item quantities, unit pricing, and tax breakdowns.
* **Payment & Cancellation Guards:** Partial and full payment tracking with overpayment prevention; atomic `cancel_invoice` service that blocks cancellation of already-paid invoices.
* **GST Return Summary & CSV Exports:** Tax summary aggregation and downloadable CSV reports, plus printable invoice views.

### 5. Pharmacy & Inventory Management (`pharmacy`)
* **FEFO Dispensing & Allergy Safety:** First-Expiry-First-Out (FEFO) batch allocation with atomic stock rollback on insufficient inventory, plus active patient allergy blocking unless explicitly overridden.
* **Batch Stock Adjustments & Expiry Alerts:** Atomic `adjust_batch_stock` ledger updates with audit reasons and a 30-day expiring batch dashboard alert list (`list_expiring_batches`).
* **Sales CSV Export:** One-click export of tenant-scoped pharmacy sales.

### 6. Laboratory & Diagnostics (`laboratory`)
* **Full Diagnostic Lifecycle:** Test catalog management, patient lab order creation with sample barcodes, sample collection tracking (`mark_sample_collected`), result entry (`record_test_result`), pathologist/doctor verification gate (`verify_lab_order`), and report delivery (`deliver_lab_report`).
* **Order Rejection & Verification Locks:** Atomic `reject_lab_order` cancels open orders while blocking edits/rejections on already verified or delivered reports.
* **Printable Lab Reports & Billing Integration:** Verified lab report print payloads and one-click conversion of lab orders into billing invoices.

### 7. Inpatient Department (`ipd`)
* **Ward & Bed Concurrency Locking:** Pessimistic row-level locking (`select_for_update`) during admission, bed transfers, and discharge to prevent double-booking.
* **Running Ledger & Safe Discharge:** Tracks inpatient charges and executes `release_admission_bed_and_guard_discharge` to atomically release beds and prevent duplicate discharges.

### 8. Hospital Administration & Biomedical Assets (`hospital`)
* **Departments & Vendors:** Multi-branch department setup and GSTIN-registered vendor management.
* **Medical Equipment & AMC Tracking:** Asset registration, preventive/corrective maintenance logging, equipment status transitions (`set_equipment_status`), and 30-day AMC expiry alerts (`list_amc_expiring_equipment`).

### 9. Human Resources & Payroll (`hr`)
* **Staff Profiles, Shifts & Duty Rosters:** Employee onboarding linked to tenant users, shift templates, and roster scheduling.
* **Attendance & Leave Workflows:** Daily attendance tracking and tenant-isolated leave submission/approval.
* **Payroll Lifecycle:** Payroll run generation, finalization (`finalize_payroll_run`), and payment settlement (`mark_payroll_run_paid`) with strict state-transition guards.

---

## 💻 System Requirements

* **Operating System:** Windows 10/11, Linux (Ubuntu 20.04+), or macOS
* **Python:** Python `3.9.13` or higher (`3.9` – `3.12` recommended)
* **Database:** SQLite 3 (default for local dev/testing) or PostgreSQL 14+ (recommended for production)
* **Package Manager:** `pip` and `venv`
* **Testing Framework:** `pytest` (`8.4+`) & `pytest-django`

---

## 🛠 Installation & Environment Setup

1. **Clone the Repository:**
   ```bash
   git clone https://github.com/alok-kumar8765/onecare_hms.git
   cd onecare_hms
   ```

2. **Create and Activate a Virtual Environment:**
   * **Windows (Command Prompt / PowerShell):**
     ```cmd
     python -m venv env
     env\Scripts\activate
     ```
   * **Linux / macOS:**
     ```bash
     python3 -m venv env
     source env/bin/activate
     ```

3. **Install Dependencies:**
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```
   *(If installing core packages manually: `pip install django==4.2.30 djangorestframework pytest pytest-django pytest-sugar`)*

4. **Configure Environment Variables:**
   Create a `.env` file in the project root (or export environment variables before running in production):
   ```env
   DJANGO_SECRET_KEY=replace-with-a-long-random-production-secret-key
   DJANGO_DEBUG=True
   DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
   ```
   > **Note:** Production settings enforce non-empty secret keys and raise configuration errors if insecure defaults are used.

---

## 🗄 Database Migrations & Initial Setup Commands

All Django management commands are executed from the `backend/` directory (or via `python backend/manage.py` from the repository root):

1. **Generate Any Pending Migrations:**
   ```bash
   python backend/manage.py makemigrations
   ```

2. **Apply All Database Migrations (`accounts`, `billing`, `clinic`, `core`, `hospital`, `hr`, `ipd`, `laboratory`, `licensing`, `pharmacy`, `tenants`):**
   ```bash
   python backend/manage.py migrate
   ```

3. **Create a Platform Superuser:**
   ```bash
   python backend/manage.py createsuperuser
   ```

4. **Provision an Initial Clinic/Hospital Tenant via Django Shell (Optional Quickstart):**
   ```bash
   python backend/manage.py shell -c "from tenants.services import provision_tenant, DeploymentPreset; t = provision_tenant(name='OneCare Demo Hospital', slug='onecare-demo', deployment_preset=DeploymentPreset.FULL_HOSPITAL); print('Provisioned Tenant ID:', t.id)"
   ```

5. **Create & Verify a Database Backup:**
   ```bash
   python backend/manage.py backup_hms
   ```

---

## 🚀 Running the Application & Test Suite

1. **Start the Development Server:**
   ```bash
   python backend/manage.py runserver
   ```
   Access the application at `http://127.0.0.1:8000/`.

2. **Run the Full Automated Regression Suite (68 Tests):**
   ```bash
   pytest
   ```

3. **Run Specific Module Tests:**
   ```bash
   pytest backend/tests/test_hms_audit_fixes.py -v
   pytest backend/tests/test_billing_phase7.py backend/tests/test_pharmacy_phase4.py -v
   ```

---

## 🔄 Data Flow Diagram (DFD)

### Level 1 System Data Flow

```mermaid
flowchart TD
    User([Staff / Admin / Doctor / Pharmacist / Lab Tech]) -->|HTTPS Request + Session/2FA| Auth[Auth & Tenant Middleware]
    Auth -->|Verify Trial / License & Module Entitlement| LicenseGate{License & Module Gate}
    LicenseGate -->|Expired / Disabled| Restricted[Restricted Read-Only / Module Disabled View]
    LicenseGate -->|Active & Permitted| Guard[_assert_staff_action_allowed RBAC & Tenant Guard]
    
    Guard -->|OPD Actions| ClinicSvc[Clinic Service: UHID, Appointments, Rx]
    Guard -->|IPD Actions| IPDSvc[IPD Service: Bed Locking, Transfers, Discharge]
    Guard -->|Lab Actions| LabSvc[Laboratory Service: Orders, Samples, Results, Verification]
    Guard -->|Pharmacy Actions| PharmSvc[Pharmacy Service: FEFO Dispense, Allergy Check, Batch Adjust]
    Guard -->|HR & Hospital Actions| OpsSvc[HR & Hospital Services: Payroll, Roster, Equipment AMC]

    ClinicSvc & IPDSvc & LabSvc & PharmSvc -->|Convert Charges| BillingSvc[Billing Service: GST Invoices, Payments, Cancellation]
    
    ClinicSvc & IPDSvc & LabSvc & PharmSvc & OpsSvc & BillingSvc -->|Atomic ORM Transactions| DB[(Multi-Tenant Database\nScoped by tenant_id & branch_id)]
    BillingSvc & PharmSvc & LabSvc -->|CSV / Print Payloads| Exports[GST CSV Returns, Lab Reports, Invoices]
```

---

## 🗂 Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    TENANT ||--o{ BRANCH : has
    TENANT ||--o{ MODULE_ENTITLEMENT : subscribes
    TENANT ||--o{ USER : employs
    TENANT ||--o{ PATIENT : registers
    BRANCH ||--o{ PATIENT : assigns

    PATIENT ||--o{ LAB_ORDER : places
    PATIENT ||--o{ IPD_ADMISSION : admitted_to
    PATIENT ||--o{ INVOICE : billed_under

    LAB_ORDER ||--|| LAB_SAMPLE : tracks
    LAB_ORDER ||--o{ LAB_ORDER_ITEM : contains
    LAB_TEST ||--o{ LAB_ORDER_ITEM : defines
    LAB_ORDER_ITEM ||--o| LAB_TEST_RESULT : produces

    WARD ||--o{ BED : contains
    WARD ||--o{ IPD_ADMISSION : hosts
    BED ||--o{ IPD_ADMISSION : occupies

    MEDICINE ||--o{ MEDICINE_BATCH : stocked_in
    TENANT ||--o{ PHARMACY_SALE : records

    INVOICE ||--o{ INVOICE_LINE_ITEM : itemized_by

    DEPARTMENT ||--o{ MEDICAL_EQUIPMENT : owns
    VENDOR ||--o{ MEDICAL_EQUIPMENT : supplies
    MEDICAL_EQUIPMENT ||--o{ EQUIPMENT_MAINTENANCE_LOG : serviced_via

    USER ||--o| STAFF_PROFILE : linked_to
    STAFF_PROFILE ||--o{ DUTY_ROSTER : scheduled_on
    STAFF_PROFILE ||--o{ ATTENDANCE_RECORD : logs
    STAFF_PROFILE ||--o{ LEAVE_REQUEST : submits
    TENANT ||--o{ PAYROLL_RUN : processes
```

---

## 📁 Project File Structure

```text
onecare_hms/
├── pytest.ini                          # Pytest & Django test settings configuration
├── requirements.txt                    # Python dependencies
├── README.md                           # Project documentation
└── backend/
    ├── manage.py                       # Django CLI entry point
    ├── config/                         # Project settings (base/prod), root URLs, WSGI/ASGI
    ├── accounts/                       # Custom User model, UserRole RBAC, 2FA TOTP, WhatsApp OTP, device alerts
    ├── tenants/                        # Tenant, Branch, ModuleEntitlement, Setup Wizard, tenant provisioning
    ├── licensing/                      # 7-day trial, signed license activation, clock-rollback & restricted mode
    ├── core/                           # Audit logs, cross-module linked workflows, print builders, backups
    ├── clinic/                         # Patient (tenant+UHID unique), Appointments, Encounters, Prescriptions
    ├── billing/                        # GST Invoices, HSN/SAC line items, payment guards, CSV GST returns
    ├── pharmacy/                       # Medicines, FEFO MedicineBatches, allergy checks, expiry alerts, sales
    ├── laboratory/                     # LabTests, LabOrders, Sample barcodes, result verification gate
    ├── ipd/                            # Wards, Beds, row-locked IPDAdmissions, transfers, safe discharge
    ├── hospital/                       # Departments, GSTIN Vendors, MedicalEquipment, AMC alerts, maintenance
    ├── hr/                             # StaffProfiles, Shifts, DutyRosters, Attendance, Leaves, PayrollRuns
    ├── templates/                      # Jinja2 / Django HTML templates (dashboards, print views, locked footer)
    └── tests/                          # 68 automated unit, security, isolation, and HTTP client tests
        ├── test_accounts_phase1.py
        ├── test_backup_allergy_ipd.py
        ├── test_billing_phase7.py
        ├── test_branch_isolation.py
        ├── test_clinic_phase3.py
        ├── test_gst_return_and_print_views.py
        ├── test_hms_audit_fixes.py
        ├── test_hospital_module.py
        ├── test_hr_module.py
        ├── test_ipd_phase6.py
        ├── test_laboratory_phase5.py
        ├── test_locked_footer.py
        ├── test_pharmacy_phase4.py
        ├── test_phase2_platform_licensing.py
        ├── test_phase8_reports_and_setup.py
        ├── test_phase9_linked_workflows_and_prod.py
        ├── test_scoping_matrix.py
        ├── test_template_rendering_and_urls.py
        ├── test_tenants_phase1.py
        └── test_trial_lock_and_activation.py
```

---

## ⚖️ Pros & Cons

### Pros
* **True Multi-Tenant & Branch Isolation:** Every query and mutation filters strictly on `tenant_id` (and `branch_id` where applicable), backed by database-level `UNIQUE` constraints and cross-tenant regression tests.
* **Atomic Financial & Clinical Integrity:** Critical operations (`cancel_invoice`, `adjust_batch_stock`, `dispense_fefo_sale`, `reject_lab_order`, `release_admission_bed_and_guard_discharge`) run inside `@transaction.atomic` blocks with row-level locking (`select_for_update`).
* **Built-In Licensing & Trial Governance:** Ready for commercial distribution with hardware/installation-bound signed licenses and automatic restricted mode upon expiry or clock tampering.
* **High Test Coverage:** 68 automated tests covering authentication lockouts, 2FA, FEFO rollbacks, allergy blocks, GST exports, tamper-evident backups, and cross-tenant boundaries.

### Cons
* **Server-Rendered UI Architecture:** Uses traditional Django/Jinja2 template rendering with full-page `POST` reloads rather than an SPA (React/Vue) frontend, which limits rich client-side interactivity on high-volume billing/pharmacy counters.
* **SQLite Default Configuration:** Out-of-the-box setup defaults to SQLite, which has limited write concurrency under heavy multi-counter hospital load compared to PostgreSQL.
* **Manual Role Constant Alignment:** View-level role sets require keeping role string constants synchronized with `accounts.models.UserRole`.

---

## 🔐 Known Bugs, Vulnerabilities & Security Hardening

### Resolved Issues & Hardening Applied
* **Cross-Tenant IDOR Prevention:** Fixed potential cross-tenant object references by scoping all service lookups (`id=..., tenant_id=tenant_id`) and rejecting cross-tenant `branch_id` assignments.
* **Double-Discharge & Bed Race Conditions:** Resolved via `IPDAdmission.objects.select_for_update()` and atomic bed status release.
* **Post-Verification Lab Tampering:** Blocked `record_test_result` and `reject_lab_order` once a lab order reaches `VERIFIED` or `DELIVERED` status.
* **Paid Invoice Cancellation:** Blocked `cancel_invoice` on invoices that already have recorded payments.
* **Auth & OTP Brute-Force:** Mitigated via account lockout, TOTP lockout, and 5-attempt invalidation on WhatsApp OTP codes.

### Potential Vulnerabilities & Things to Watch in Production
1. **CSRF & Session Cookie Security:** Ensure `CSRF_COOKIE_SECURE = True`, `SESSION_COOKIE_SECURE = True`, and `SECURE_SSL_REDIRECT = True` are active behind HTTPS in production.
2. **File Upload Validation (`Patient.photo`):** Enforce strict MIME-type, file-size, and image-header validation on patient photo uploads and serve media from an isolated non-executable storage bucket/path.
3. **Granular Guard Coverage on Secondary POST Actions:** While destructive/critical actions (`cancel_invoice`, `adjust_batch_stock`, `reject_lab_order`, `discharge_admission`, `finalize_payroll`, `mark_payroll_paid`, `set_equipment_status`) enforce role guards, audit any remaining secondary `POST` actions if stricter per-role segregation is needed for your hospital policy.
4. **Rate Limiting on Public Endpoints:** Add reverse-proxy (Nginx/Cloudflare) or DRF throttling on login and OTP request endpoints in production deployments.

---

## 🚧 Current Limitations

* **No Automated Payment Gateway Webhook Integration:** Billing records manual/counter payments (`cash`, `card`, `UPI` reference) rather than live Razorpay/PayU webhook reconciliation.
* **No HL7 / FHIR / LIS Machine Interfacing:** Laboratory test results are entered manually through the web UI/API rather than ingested directly from automated pathology analyzers via HL7/ASTM protocols.
* **Mocked WhatsApp OTP Provider:** WhatsApp OTP delivery uses an internal/mock provider interface that requires wiring to Meta WhatsApp Cloud API or Twilio credentials for live SMS/WhatsApp dispatch.
* **Single-Node Backup Rotation:** `backup_hms` writes and verifies local backup archives; off-site S3/cloud replication must be configured externally via cron/scheduler.

---

## 🗺 Future Roadmap & Planned Updates

* [ ] **PostgreSQL Production Docker Compose:** Turnkey `docker-compose.yml` with PostgreSQL, Gunicorn, Redis cache, and Nginx reverse proxy.
* [ ] **Live WhatsApp Cloud API & SMS Gateway Adapter:** Pluggable notification backend for appointment reminders, OTPs, and verified lab report PDF links.
* [ ] **HL7 / LIS Device Integration:** REST/webhook ingestion endpoint for automated hematology and biochemistry analyzers.
* [ ] **Insurance / TPA & Ayushman Bharat (ABDM) Claims:** Pre-authorization tracking, TPA tariff slabs, and ABHA health ID linking.
* [ ] **Barcode & Thermal Receipt Printing:** Direct ESC/POS thermal receipt formatting for pharmacy POS and lab sample labels.

---

## 🤝 Contributing

Contributions, bug reports, and feature enhancements are welcome!

1. **Fork the repository** on GitHub: [https://github.com/alok-kumar8765](https://github.com/alok-kumar8765)
2. **Create a feature branch:**
   ```bash
   git checkout -b feature/your-feature-name
   ```
3. **Commit your changes** with clear, descriptive messages:
   ```bash
   git commit -m "feat: add TPA claim tracking to billing module"
   ```
4. **Run the full test suite** to ensure zero regressions:
   ```bash
   pytest
   ```
5. **Push to your fork and open a Pull Request.**

---

## 🙏 Acknowledgements & Support

* **Author & Maintainer:** [Alok Kumar (@alok-kumar8765)](https://github.com/alok-kumar8765)
* Built with **Django**, **Django REST Framework**, **Tailwind CSS**, and **Pytest**.

If you find **OneCare HMS ERP** useful for your clinic, hospital, or learning, please consider **giving the repository a ⭐ Star on GitHub** to support ongoing development!