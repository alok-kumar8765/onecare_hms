# backend/integrations/serializers.py
from rest_framework import serializers


class IntegrationsStatusSerializer(serializers.Serializer):
    tenant_id = serializers.CharField(allow_null=True)
    payments = serializers.DictField()
    whatsapp = serializers.DictField()
    sms = serializers.DictField()
    email = serializers.DictField()
    ai = serializers.DictField()
    storage_backup = serializers.DictField()