from django.shortcuts import render

# Create your views here.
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