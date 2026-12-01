
from django.contrib import admin, messages
from django.utils import timezone

from .models import InstallationLicense, LicenseStatus


@admin.register(InstallationLicense)
class InstallationLicenseAdmin(admin.ModelAdmin):

    list_display = (
        "installation_id",
        "tenant_id",
        "provider_mode",
        "status",
        "trial_expires_at",
        "license_expires_at",
        "last_verified_at",
    )

    list_filter = (
        "status",
        "provider_mode",
    )

    search_fields = (
        "installation_id",
        "tenant_id",
    )

    readonly_fields = (
        "installation_id",
        "created_at",
        "updated_at",
        "last_seen_monotonic_ts",
    )

    fieldsets = (
        ("Installation Details", {
            "fields": (
                "installation_id",
                "tenant_id",
                "provider_mode",
                "status",
            )
        }),
        ("Trial Information", {
            "fields": (
                "trial_started_at",
                "trial_expires_at",
            )
        }),
        ("License Information", {
            "fields": (
                "license_expires_at",
                "last_verified_at",
                "licensed_modules",
                "signed_token",
            )
        }),
        ("Security & Monitoring", {
            "fields": (
                "last_seen_monotonic_ts",
                "created_at",
                "updated_at",
            )
        }),
    )

    actions = (
        "activate_license_status",
        "restrict_licenses",
        "revoke_licenses",
    )

    @admin.action(description="Mark selected licenses as ACTIVE")
    def activate_license_status(self, request, queryset):
        updated = queryset.update(
            status=LicenseStatus.ACTIVE,
            last_verified_at=timezone.now(),
        )
        self.message_user(
            request,
            f"{updated} license(s) marked ACTIVE.",
            messages.SUCCESS,
        )

    @admin.action(description="Move selected licenses to RESTRICTED mode")
    def restrict_licenses(self, request, queryset):
        updated = queryset.update(
            status=LicenseStatus.RESTRICTED,
        )
        self.message_user(
            request,
            f"{updated} license(s) restricted.",
            messages.WARNING,
        )

    @admin.action(description="Revoke selected licenses")
    def revoke_licenses(self, request, queryset):
        updated = queryset.update(
            status=LicenseStatus.REVOKED,
        )
        self.message_user(
            request,
            f"{updated} license(s) revoked.",
            messages.WARNING,
        )

    def has_delete_permission(self, request, obj=None):
        return False
