# OneCare HMS — Architectural & Technical Decisions

## ADR-001: Shared-Schema Multi-Tenancy with Mandatory `tenant_id` and `branch_id`
- **Context:** OneCare HMS must support both standalone single-branch clinics and multi-branch hospital networks on a single deployment without schema-per-tenant migration overhead.
- **Decision:** Every operational model stores a mandatory `tenant_id` (UUID) and, where branch-scoped, `branch_id` (UUID). Tenant and branch context are resolved server-side from the authenticated user/session (`request.user.tenant_id`, `request.active_tenant_id`, `request.branch_id`), never trusted blindly from client payload IDs.
- **Consequences:** All service queries must filter explicitly by `tenant_id`, and cross-tenant branch/entity references are rejected at the service layer and verified via isolation tests.

## ADR-002: Service-Layer-First Business Logic Shared Between Jinja2 Views and DRF APIs
- **Context:** Both server-rendered web dashboards (`backend/jinja2/`) and REST endpoints (`/api/v1/`) execute identical clinical, inventory, and financial workflows.
- **Decision:** All state transitions, validations, `@transaction.atomic` blocks, `select_for_update()` row locks, and `AuditLog` writes live in `<app>/services.py`. Views and DRF API views act as thin transport/permission adapters calling those service functions.
- **Consequences:** Zero duplicated business rules between web forms and API calls; high unit/integration testability.

## ADR-003: Patient-Data-Safe Restricted Mode for Licensing & Trial Expiration
- **Context:** Hard-locking a hospital application on trial/license expiry can endanger patient care if clinicians cannot view active prescriptions, allergies, or lab reports.
- **Decision:** `LicenseEnforcementMiddleware` blocks operational state-mutating requests (`POST`, `PUT`, `PATCH`, `DELETE`) with HTTP `403` (`LICENSE_RESTRICTED`) and redirects web navigation to `/licensing/status/?expired=1` when expired or when monotonic clock rollback (>300s) is detected, while preserving read-only access to critical patient records and license activation routes.
- **Consequences:** Protects vendor IP via offline-verifiable HMAC-SHA256 signed tokens (`tools/generate_license_key.py`) without compromising emergency patient safety.

## ADR-004: Defense-in-Depth View Action Guards (`_assert_staff_action_allowed`)
- **Context:** Dashboard views handle multiple `POST` `action` submissions in a single endpoint. Relying solely on template button visibility is insufficient against crafted `POST` requests.
- **Decision:** Destructive or high-impact `POST` actions (`cancel_invoice`, `adjust_batch_stock`, `reject_lab_order`, `discharge_admission`, `finalize_payroll`, `mark_payroll_paid`, `set_equipment_status`) invoke `_assert_staff_action_allowed` to validate authentication, active tenant match, `UserRole` authorization, and `ModuleEntitlement` status before executing service logic.
- **Consequences:** Consistent RBAC and tenant enforcement across both UI and direct `POST` requests.

## ADR-005: Tamper-Evident Local & Pluggable Backups (`backup_hms`)
- **Context:** Self-hosted clinics and hospitals require reliable database backups with integrity verification before restoration.
- **Decision:** `python backend/manage.py backup_hms` produces timestamped database snapshots paired with `.sha256` checksum files, verifies checksums prior to restore, and enforces backup rotation.
- **Consequences:** Prevents silent corruption or tampered backup restoration during disaster recovery.