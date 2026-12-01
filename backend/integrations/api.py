# backend/integrations/api.py
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from .serializers import IntegrationsStatusSerializer
from .services import get_integrations_status


class IntegrationsStatusAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        tenant_id = (
            getattr(request, "active_tenant_id", None)
            or getattr(request.user, "tenant_id", None)
        )
        payload = get_integrations_status(tenant_id=tenant_id)
        return Response(IntegrationsStatusSerializer(payload).data)