# OneCare HMS — Project Progress Tracker

## Completed Phases (Verified in Codebase & 68-Test Suite)
- [x] **Phase 1 — Foundation, Accounts, Tenants & Licensing Models:** Custom `User` & `UserRole` RBAC, login lockout, TOTP 2FA, new-device alerts, WhatsApp OTP, `Tenant`/`Branch`/`ModuleEntitlement` provisioning, Jinja2 `base.html` + locked developer footer (`core/branding.py`).
- [x] **Phase 2 — Platform Administration & Trial/License Lock:** 7-day trial initialization, monotonic clock-rollback detection, `LicenseEnforcementMiddleware` restricted mode, HMAC-SHA256 signed license activation, and `tools/generate_license_key.py`.
- [x] **Phase 3 — Clinic & OPD Management:** Tenant-unique UHID patient registration, duplicate patient detection, branch alignment checks, appointments, encounters, prescriptions, and module entitlement guards.
- [x] **Phase 4 — Pharmacy & FEFO Inventory:** Medicine & batch catalog, atomic FEFO dispensing with rollback on insufficient stock, allergy check & override audit, batch stock adjustments, 30-day expiry alerts, and sales CSV export.
- [x] **Phase 5 — Laboratory & Diagnostics:** Lab test catalog, barcode sample collection, test result entry, pathologist/doctor verification gate, post-verification lock, order rejection guard, CSV export, and HTML print report.
- [x] **Phase 6 — Hospital Assets & IPD Management:** Departments, GSTIN vendors, medical equipment, maintenance logs, AMC 30-day alerts, wards, beds, row-locked IPD admissions, transfers, running ledger, and safe bed-release discharge.
- [x] **Phase 7 — Billing & Indian GST Compliance:** Atomic invoice creation with HSN/SAC codes, partial/full payment tracking, overpayment guard, unpaid-only invoice cancellation, GST return summary & CSV export, and HTML invoice print view.
- [x] **Phase 8 & 9 — Setup Wizard, Linked Workflows, Backups & Prod Settings:** No-shell Setup Wizard, cross-module conversion to billing invoices, `backup_hms` SHA-256 backup/verify/restore, and `config.settings.prod` secret validation.
- [x] **View Wiring & Action Guards:** Wired service helpers into `billing`, `pharmacy`, `laboratory`, `ipd`, `hr`, and `hospital` views with `_assert_staff_action_allowed` tenant/role/module guards.

## In Progress — Infrastructure & Documentation Hardening
- [ ] **Phase 10A — Documentation Synchronization:**
  - [x] Update `docs/PROJECT_MASTER.md`
  - [x] Update `docs/TASKS.md`
  - [x] Populate `docs/DECISIONS.md`
  - [ ] Populate `docs/DATABASE_SCHEMA.md` (requires inspecting `models.py` across apps)
  - [ ] Populate `docs/API_DOCUMENTATION.md` & `docs/END POINTS.md` (requires inspecting `config/urls.py` and `*/urls.py`, `*/api_urls.py`)
  - [ ] Clean up `docs/DEPLOYEMENT_GUIDE.md`, `docs/SETUP_GUIDE.md`, and `docs/DEVELOPMENT_STATUS.md`
- [ ] **Phase 10B — GitHub Actions CI/CD (`.github/workflows/ci.yml`):**
  - [ ] Inspect `backend/requirements/*.txt`, `pytest.ini`, and `backend/config/settings/*.py`
  - [ ] Create `.github/workflows/ci.yml` running `manage.py check`, `makemigrations --check --dry-run`, and `pytest`
- [ ] **Phase 10C — Docker, Nginx & Production Deployment (`deploy/`):**
  - [ ] Inspect `backend/config/settings/base.py`, `dev.py`, `prod.py`, `backend/requirements/prod.txt`, and `.env.example`
  - [ ] Implement `deploy/Dockerfile`, `deploy/docker-compose.yml`, `deploy/docker-compose.prod.yml`, and `deploy/nginx.conf`

## Pending — Clinical Reporting Features
- [ ] **Patient Discharge Report / Summary:** Printable and structured JSON discharge summary (admission/discharge dates, diagnosis, treatment summary, doctor advice, discharge medications, follow-up, billing summary, bed release status).
- [ ] **Doctor's Consolidated Patient Reports:** Unified doctor view aggregating patient demographics/allergies, OPD & IPD encounters, prescriptions, vitals, and verified lab reports with strict doctor/tenant permissions.