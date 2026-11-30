# backend/hospital/urls.py
from django.urls import path
from .views import hospital_admin_view, hospital_health_view

urlpatterns = [
    path("dashboard/", hospital_admin_view, name="hospital-dashboard"),
    path("health/", hospital_health_view, name="hospital-health"),
]