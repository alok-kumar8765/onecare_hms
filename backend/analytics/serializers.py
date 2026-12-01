# backend/analytics/serializers.py
from rest_framework import serializers


class AnalyticsSummarySerializer(serializers.Serializer):
    tenant_id = serializers.CharField()
    branch_id = serializers.CharField(allow_null=True)
    as_of_date = serializers.CharField()
    patients_total = serializers.IntegerField()
    today_appointments = serializers.IntegerField()
    month_opd_encounters = serializers.IntegerField()
    active_ipd_admissions = serializers.IntegerField()
    available_beds = serializers.IntegerField()
    total_beds = serializers.IntegerField()
    pending_lab_orders = serializers.IntegerField()
    expired_medicine_batches = serializers.IntegerField()
    billed_total = serializers.CharField()
    paid_total = serializers.CharField()
    monthly_expenses = serializers.CharField()
    monthly_pharmacy_sales = serializers.CharField()