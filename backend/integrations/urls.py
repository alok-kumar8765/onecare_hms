# backend/integrations/urls.py
from django.urls import path
from .views import integrations_status_view

urlpatterns = [
    path("status/", integrations_status_view, name="integrations-status"),
]