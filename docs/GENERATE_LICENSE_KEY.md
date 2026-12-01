# OneCare HMS — License Generation & Client Setup Guide (Owner Reference)

## 1. Key Roles (Never Mix These Up)
- **Private Signing Key (Owner Only):** Stays ONLY on your machine / Central Owner Portal server. Used to **sign** license tokens. Never ship it to a client.
- **Public Verification Key (Client HMS):** Safe to configure on the client's HMS installation. Used only to **verify** that a token came from you.

---

## 2. Setting Up a New Client Installation
1. **Provision / Identify the Client:**
   - Note the client's **Tenant ID** (`tenant_id`) and **Installation ID** (`installation_id`) from the HMS installation / license status screen.
   - Start with the standard **7-day trial** (`TRIAL`) if needed while onboarding.
2. **Configure Public Verification on the Client HMS:**
   - Set the client HMS's license provider configuration and Ed25519 **public key** (do not place any private key on the client machine).
3. **Generate the License Token (Owner Side):**
   - Select the client, `tenant_id`, and `installation_id`.
   - Choose the validity period (**30, 90, 180, 365 days**, or **custom** start/end dates), allowed **modules**, and **branch limit**.
   - Generate and copy/export the signed token.
4. **Activate on the Client HMS:**
   - Have the client's authorized admin paste the token into `/licensing/status/` (or submit it to `POST /api/v1/licensing/activate/`).
   - The HMS verifies the signature, checks `tenant_id`, `installation_id`, modules, and expiry, and switches status to `ACTIVE`.

---

## 3. When an Existing Client Key Expires (Renewal Flow)
1. **Expired State (`RESTRICTED`):**
   - Once `license_expires_at` (or `trial_expires_at`) passes, operational writes are locked in **Patient-Data-Safe Restricted Mode**, while read access and `/licensing/status/` remain reachable.
2. **Issue a Renewal Token:**
   - Do **not** simply flip a status flag in the database—issue a **newly signed token** for the same `tenant_id` and `installation_id` with a new `license_id` and updated expiry date.
3. **Apply Renewal:**
   - Share the new token with the client admin and activate it via `/licensing/status/` or `/api/v1/licensing/activate/`.

---

## 4. Admin Panel vs. CLI
- **Central Owner Portal / Admin UI:** Best for day-to-day management—tracking hospitals/clinics, installations, expiry dates, renewals, revocations, audit logs, and generating tokens from a form. (Must be kept separate from the customer-facing HMS admin panel.)
- **CLI Tool (`tools/generate_license_key.py`):** Useful for quick local/scripted generation or offline verification during development and operations. *(Note: Current `tools/generate_license_key.py` uses HMAC-SHA256 and should be upgraded to Ed25519 alongside the licensing provider.)*