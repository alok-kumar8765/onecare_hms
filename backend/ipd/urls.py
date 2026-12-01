# backend/ipd/urls.py
from django.urls import path
from .views import ipd_dashboard_view,ipd_discharge_report_view

urlpatterns = [
    path("dashboard/", ipd_dashboard_view, name="ipd-dashboard"),
    path("admissions/<uuid:admission_id>/discharge-report/", ipd_discharge_report_view, name="ipd-discharge-report"),
]