# backend/clinic/urls.py
from django.urls import path
from .views import *

urlpatterns = [
    path("dashboard/", clinic_dashboard_view, name="clinic-dashboard"),
    path("prescriptions/<uuid:prescription_id>/print/", prescription_print_view, name="clinic-prescription-print"),
    path("patients/<uuid:patient_id>/consolidated-report/", doctor_patient_report_view, name="clinic-patient-consolidated-report"),
]