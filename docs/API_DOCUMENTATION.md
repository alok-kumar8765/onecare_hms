# OneCare HMS — API & Route Documentation

> Grounded in `backend/config/urls.py` and `backend/config/settings/base.py`. Only routes and configuration keys verified in code are listed below.

---

## 1. System & Health Endpoints

- **Root Entry (`/`):** Redirects authenticated users to `get_default_home_url_name(request.user)` and unauthenticated users to `accounts-login`.
- **Health Check (`/api/v1/health/`):** Returns JSON `{"status": "ok", "service": "OneCare HMS", "api_version": "v1", "tenant_resolved": <bool>}`.
- **Django Admin (`/admin/`):** Standard Django admin site.

---

## 2. Versioned REST API Modules (`/api/v1/...`)

Configured with Django REST Framework (`SessionAuthentication`, `IsAuthenticated` default permission, and `anon` / `user` rate throttling):

- `/api/v1/accounts/` (`accounts.api_urls`)
- `/api/v1/tenants/` (`tenants.api_urls`)
- `/api/v1/licensing/` (`licensing.api_urls`)
- `/api/v1/clinic/` (`clinic.api_urls`)
- `/api/v1/pharmacy/` (`pharmacy.api_urls`)
- `/api/v1/laboratory/` (`laboratory.api_urls`)
- `/api/v1/ipd/` (`ipd.api_urls`)
- `/api/v1/billing/` (`billing.api_urls`)

---

## 3. Web UI Routes

Mounted directly in `backend/config/urls.py`:

- `/accounts/` (`accounts.urls`)
- `/tenants/` (`tenants.urls`)
- `/licensing/` (`licensing.urls`)
- `/clinic/` (`clinic.urls`)
- `/pharmacy/` (`pharmacy.urls`)
- `/laboratory/` (`laboratory.urls`)
- `/ipd/` (`ipd.urls`)
- `/billing/` (`billing.urls`)
- `/core/` (`core.urls`)
- `/hr/` (`hr.urls`)
- `/hospital/` (`hospital.urls`)

---

## 4. Media Serving in Development

When `DEBUG = True`, `config/urls.py` serves `MEDIA_URL` (`/media/`) from `MEDIA_ROOT`. In production (`config.settings.prod`, where `DEBUG = False`), static and media files should be served by the web/reverse-proxy server rather than Django's `static()` URL helper.