# backend/analytics/api.py
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from .serializers import AnalyticsSummarySerializer
from .services import build_tenant_analytics_summary


class AnalyticsSummaryAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        tenant_id = (
            getattr(request, "active_tenant_id", None)
            or getattr(request.user, "tenant_id", None)
        )
        if not tenant_id:
            return Response({"detail": "No tenant context found."}, status=403)
        branch_id = getattr(request, "active_branch_id", None)
        data = build_tenant_analytics_summary(tenant_id=tenant_id, branch_id=branch_id)
        return Response(AnalyticsSummarySerializer(data).data)