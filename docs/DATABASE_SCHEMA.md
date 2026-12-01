# OneCare HMS — Database Schema (Verified Models)

> Grounded strictly in inspected `models.py` files across `tenants`, `accounts`, `clinic`, `billing`, `pharmacy`, `ipd`, `laboratory`, `hospital`, `hr`, and `licensing`.

---

## 1. Base Mixins & Scoping Conventions

- `TimeStampedModel` (`core.models`): Provides timestamp fields (`created_at`, etc.) across models.
- `TenantScopedModel` (`core.models`): Scopes records by `tenant_id`.
- `BranchScopedModel` (`core.models`): Scopes records by `tenant_id` and `branch_id`[cite: 26, 27, 28, 29, 30, 31, 32, 33, 34, 35].

---

## 2. `tenants` (`backend/tenants/models.py`)

- `SubscriptionPlan`: `code` (unique), `name`, `deployment_preset` (`DeploymentPreset`), `max_branches`, `default_modules` (JSON), `is_active`.
- `Tenant`: `name`, `slug` (unique), `legal_name`, `gstin`, `contact_email`, `contact_phone`, `address`, `is_active`, `plan` (`ForeignKey` -> `SubscriptionPlan`, `PROTECT`).
- `Branch`: `tenant` (`ForeignKey` -> `Tenant`, `CASCADE`), `name`, `code`, `is_main`, `is_active`, `phone_number`, `address`; unique on `("tenant", "code")`.
- `ModuleEntitlement`: `tenant` (`ForeignKey` -> `Tenant`, `CASCADE`), `module_code` (`ModuleCode`), `is_enabled`; unique on `("tenant", "module_code")`.
- `UserBranchAccess`: `tenant` (`ForeignKey` -> `Tenant`, `CASCADE`), `branch` (`ForeignKey` -> `Branch`, `CASCADE`), `user` (`ForeignKey` -> `AUTH_USER_MODEL`, `CASCADE`), `can_manage_branch`; unique on `("branch", "user")`.
- `PlatformAnnouncement`: `title`, `message`, `is_active`, `created_by` (`ForeignKey` -> `AUTH_USER_MODEL`, `SET_NULL`)[cite: 26].

---

## 3. `accounts` (`backend/accounts/models.py`)

- `User` (`AbstractUser`): UUID primary key `id`, `tenant_id`, `primary_branch_id`, `role` (`UserRole`), `phone_number`, `profile_photo` (`ImageField`, <=2 MB, `.jpg`/`.jpeg`/`.png`/`.webp`), `two_factor_enabled`, `totp_secret`, `totp_verified`, `failed_login_attempts`, `locked_until`.
- `UserDevice`: `tenant_id`, `user` (`ForeignKey` -> `User`, `CASCADE`), `device_fingerprint`, `device_label`, `ip_address`, `is_trusted`, `approved_at`, `last_seen_at`; unique on `("user", "device_fingerprint")`.
- `WhatsAppOTPChallenge`: `tenant_id`, `user` (`ForeignKey` -> `User`, `CASCADE`), `phone_number`, `code_hash`, `expires_at`, `consumed_at`, `attempts`, `provider_mode`[cite: 27].

---

## 4. `clinic` (`backend/clinic/models.py`)

- `Patient` (`BranchScopedModel`): `uhid`, `full_name`, `gender` (`Gender`), `date_of_birth`, `phone_number`, `email`, `abha_number`, `blood_group`, `address`, `allergies_notes` (`allergies` property), `photo` (`ImageField`, <=2 MB, `.jpg`/`.jpeg`/`.png`/`.webp`), `is_active`; unique on `("tenant_id", "uhid")`.
- `Appointment` (`BranchScopedModel`): `patient` (`ForeignKey` -> `Patient`, `CASCADE`), `doctor` (`ForeignKey` -> `AUTH_USER_MODEL`, `SET_NULL`), `visit_date`, `token_number`, `reason`, `status` (`AppointmentStatus`).
- `OPDEncounter` (`BranchScopedModel`): `patient` (`ForeignKey` -> `Patient`, `CASCADE`), `appointment` (`OneToOneField` -> `Appointment`, `SET_NULL`), `doctor` (`ForeignKey` -> `AUTH_USER_MODEL`, `SET_NULL`), `encounter_date`, `chief_complaint`, `vitals_summary`, `clinical_notes`, `diagnosis`, `follow_up_date`.
- `Prescription` (`BranchScopedModel`): `encounter` (`ForeignKey` -> `OPDEncounter`, `CASCADE`), `patient` (`ForeignKey` -> `Patient`, `CASCADE`), `prescribed_by` (`ForeignKey` -> `AUTH_USER_MODEL`, `SET_NULL`), `advice`.
- `PrescriptionItem` (`TimeStampedModel`): `prescription` (`ForeignKey` -> `Prescription`, `CASCADE`), `medicine_name`, `dosage`, `frequency`, `duration`, `instructions`[cite: 28].

---

## 5. `billing` (`backend/billing/models.py`)

- `Invoice` (`BranchScopedModel`): `invoice_number` (unique), `patient` (`ForeignKey` -> `Patient`, `SET_NULL`), `customer_name`, `status` (`InvoiceStatus`), `subtotal_amount`, `gst_amount`, `discount_amount`, `total_amount`, `paid_amount`, `notes`; `balance_due` is `0.00` when `CANCELLED`.
- `InvoiceLineItem` (`TimeStampedModel`): `invoice` (`ForeignKey` -> `Invoice`, `CASCADE`), `description`, `category`, `quantity`, `unit_price`, `gst_rate_percent`, `line_total`, `hsn_sac_code`.
- `PaymentTransaction` (`BranchScopedModel`): `invoice` (`ForeignKey` -> `Invoice`, `CASCADE`), `method` (`PaymentMethod`), `amount`, `reference_no`, `received_by` (`ForeignKey` -> `AUTH_USER_MODEL`, `SET_NULL`).
- `ExpenseEntry` (`BranchScopedModel`): `title`, `category`, `expense_date`, `amount`, `gst_amount`, `vendor_name`, `notes`, `recorded_by` (`ForeignKey` -> `AUTH_USER_MODEL`, `SET_NULL`)[cite: 29].

---

## 6. `pharmacy` (`backend/pharmacy/models.py`)

- `Medicine` (`TenantScopedModel`): `brand_name`, `generic_name`, `salt_composition`, `manufacturer`, `gst_rate_percent`, `reorder_level`, `is_controlled_drug`, `is_active`.
- `Supplier` (`TenantScopedModel`): `name`, `gstin`, `phone_number`, `address`, `is_active`.
- `MedicineBatch` (`BranchScopedModel`): `medicine` (`ForeignKey` -> `Medicine`, `CASCADE`), `supplier` (`ForeignKey` -> `Supplier`, `SET_NULL`), `batch_number`, `expiry_date`, `quantity_on_hand`, `purchase_rate`, `mrp`; `is_expired` property.
- `PharmacySale` (`BranchScopedModel`): `invoice_number` (unique), `customer_name`, `subtotal_amount`, `gst_amount`, `total_amount`.
- `PharmacySaleItem` (`TimeStampedModel`): `sale` (`ForeignKey` -> `PharmacySale`, `CASCADE`), `medicine` (`ForeignKey` -> `Medicine`, `PROTECT`), `batch` (`ForeignKey` -> `MedicineBatch`, `PROTECT`), `quantity`, `unit_price`, `gst_amount`, `line_total`.
- `StockMovement` (`BranchScopedModel`): `medicine` (`ForeignKey` -> `Medicine`, `CASCADE`), `batch` (`ForeignKey` -> `MedicineBatch`, `SET_NULL`), `movement_type` (`StockMovementType`), `quantity_delta`, `reference_id`, `notes`[cite: 30].

---

## 7. `ipd` (`backend/ipd/models.py`)

- `Ward` (`BranchScopedModel`): `code`, `name`, `ward_type` (`WardType`), `daily_charge`, `gst_rate_percent`, `is_active`; unique on `("tenant_id", "code")`.
- `Bed` (`BranchScopedModel`): `ward` (`ForeignKey` -> `Ward`, `CASCADE`), `bed_number`, `status` (`BedStatus`), `notes`; unique on `("tenant_id", "bed_number")`.
- `IPDAdmission` (`BranchScopedModel`): `admission_number` (unique), `patient` (`ForeignKey` -> `Patient`, `CASCADE`), `ward` (`ForeignKey` -> `Ward`, `PROTECT`), `bed` (`ForeignKey` -> `Bed`, `PROTECT`), `admitting_doctor` (`ForeignKey` -> `AUTH_USER_MODEL`, `SET_NULL`), `admitted_at`, `discharged_at`, `status` (`AdmissionStatus`), `admission_reason`, `discharge_summary`, `subtotal_amount`, `gst_amount`, `total_amount`.
- `IPDRoundNote` (`BranchScopedModel`): `admission` (`ForeignKey` -> `IPDAdmission`, `CASCADE`), `recorded_by` (`ForeignKey` -> `AUTH_USER_MODEL`, `SET_NULL`), `vitals`, `clinical_notes`, `treatment_plan`.
- `IPDBillingItem` (`TimeStampedModel`): `admission` (`ForeignKey` -> `IPDAdmission`, `CASCADE`), `description`, `quantity`, `unit_rate`, `gst_rate_percent`, `line_total`[cite: 31].

---

## 8. `laboratory` (`backend/laboratory/models.py`)

- `LabTest` (`TenantScopedModel`): `code`, `name`, `department`, `sample_type`, `reference_range`, `unit`, `price`, `gst_rate_percent`, `is_active`; unique on `("tenant_id", "code")`.
- `LabPackage` (`TenantScopedModel`): `code`, `name`, `tests` (`ManyToManyField` -> `LabTest`), `package_price`, `is_active`; unique on `("tenant_id", "code")`.
- `LabOrder` (`BranchScopedModel`): `order_number` (unique), `patient` (`ForeignKey` -> `Patient`, `CASCADE`), `ordered_by` (`ForeignKey` -> `AUTH_USER_MODEL`, `SET_NULL`), `status` (`LabOrderStatus`), `subtotal_amount`, `gst_amount`, `total_amount`, `delivered_at`, `notes`.
- `LabOrderItem` (`TimeStampedModel`): `order` (`ForeignKey` -> `LabOrder`, `CASCADE`), `test` (`ForeignKey` -> `LabTest`, `PROTECT`), `price`, `gst_amount`.
- `LabSample` (`BranchScopedModel`): `order` (`OneToOneField` -> `LabOrder`, `CASCADE`), `barcode` (unique), `sample_type`, `collected_at`, `collected_by` (`ForeignKey` -> `AUTH_USER_MODEL`, `SET_NULL`).
- `LabResult` (`BranchScopedModel`): `order_item` (`OneToOneField` -> `LabOrderItem`, `CASCADE`), `observed_value`, `unit`, `reference_range`, `is_abnormal`, `remarks`, `entered_by` (`ForeignKey` -> `AUTH_USER_MODEL`, `SET_NULL`), `entered_at`, `is_verified`, `verified_by` (`ForeignKey` -> `AUTH_USER_MODEL`, `SET_NULL`), `verified_at`[cite: 32].

---

## 9. `hospital` (`backend/hospital/models.py`)

- `Department` (`BranchScopedModel`): `name`, `code`, `description`, `head_of_department` (`ForeignKey` -> `AUTH_USER_MODEL`, `SET_NULL`), `is_active`; unique on `("tenant_id", "code")`.
- `Vendor` (`BranchScopedModel`): `name`, `code`, `contact_person`, `phone_number`, `email`, `gstin`, `address`, `is_active`; unique on `("tenant_id", "code")`.
- `MedicalEquipment` (`BranchScopedModel`): `name`, `asset_tag`, `department` (`ForeignKey` -> `Department`, `SET_NULL`), `vendor` (`ForeignKey` -> `Vendor`, `SET_NULL`), `manufacturer`, `model_number`, `serial_number`, `purchase_date`, `purchase_cost`, `amc_provider`, `amc_expires_on`, `status` (`EquipmentStatus`); unique on `("tenant_id", "asset_tag")`.
- `EquipmentMaintenanceLog` (`BranchScopedModel`): `equipment` (`ForeignKey` -> `MedicalEquipment`, `CASCADE`), `scheduled_date`, `completed_date`, `maintenance_type`, `cost`, `notes`, `status` (`MaintenanceStatus`), `performed_by` (`ForeignKey` -> `AUTH_USER_MODEL`, `SET_NULL`)[cite: 33].

---

## 10. `hr` (`backend/hr/models.py`)

- `ShiftTemplate` (`BranchScopedModel`): `name`, `code`, `start_time`, `end_time`, `is_night_shift`, `is_active`; unique on `("tenant_id", "code")`.
- `StaffProfile` (`BranchScopedModel`): `user` (`ForeignKey` -> `AUTH_USER_MODEL`, `CASCADE`), `employee_code`, `department_name`, `designation`, `specialization`, `qualification`, `registration_number`, `date_of_joining`, `date_of_exit`, `base_salary`, `hra_amount`, `allowance_amount`, `deduction_amount`, `employment_status` (`StaffEmploymentStatus`); unique on `("tenant_id", "employee_code")`.
- `DutyRoster` (`BranchScopedModel`): `staff` (`ForeignKey` -> `StaffProfile`, `CASCADE`), `shift` (`ForeignKey` -> `ShiftTemplate`, `SET_NULL`), `roster_date`, `notes`; unique on `("tenant_id", "staff", "roster_date")`.
- `AttendanceRecord` (`BranchScopedModel`): `staff` (`ForeignKey` -> `StaffProfile`, `CASCADE`), `attendance_date`, `status` (`AttendanceStatus`), `check_in_at`, `check_out_at`, `remarks`; unique on `("tenant_id", "staff", "attendance_date")`.
- `LeaveRequest` (`BranchScopedModel`): `staff` (`ForeignKey` -> `StaffProfile`, `CASCADE`), `leave_type` (`LeaveType`), `start_date`, `end_date`, `reason`, `status` (`LeaveRequestStatus`), `reviewed_by` (`ForeignKey` -> `AUTH_USER_MODEL`, `SET_NULL`), `reviewed_at`.
- `PayrollRun` (`BranchScopedModel`): `period_year`, `period_month`, `status` (`PayrollRunStatus`), `total_gross`, `total_deductions`, `total_net`, `finalized_at`; unique on `("tenant_id", "period_year", "period_month")`.
- `PayslipEntry` (`TimeStampedModel`): `payroll_run` (`ForeignKey` -> `PayrollRun`, `CASCADE`), `staff` (`ForeignKey` -> `StaffProfile`, `CASCADE`), `gross_pay`, `deductions`, `net_pay`; unique on `("payroll_run", "staff")`[cite: 34].

---

## 11. `licensing` (`backend/licensing/models.py`)

- `InstallationLicense` (`TimeStampedModel`): `installation_id` (UUID, unique, non-editable), `tenant_id`, `provider_mode`, `status` (`LicenseStatus`), `trial_started_at`, `trial_expires_at`, `license_expires_at`, `last_verified_at`, `last_seen_monotonic_ts`, `signed_token`, `licensed_modules` (JSON); `is_write_allowed` property[cite: 35].