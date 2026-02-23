from __future__ import annotations

from datetime import timedelta

from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .ai_analytics import build_ai_analytics_payload


# Summary: Служебная функция `_parse_optional_int` выполняет внутренний шаг обработки данных.
def _parse_optional_int(raw_value, field_name: str):
    if raw_value in (None, ''):
        return None
    try:
        return int(raw_value)
    except Exception:
        raise ValueError(f'{field_name} must be integer')


# Summary: Служебная функция `_parse_date` выполняет внутренний шаг обработки данных.
def _parse_date(raw_value, field_name: str):
    if raw_value in (None, ''):
        return None
    try:
        return timezone.datetime.strptime(str(raw_value), '%Y-%m-%d').date()
    except Exception:
        raise ValueError(f'{field_name} must be YYYY-MM-DD')


# Summary: Класс `AIAnalyticsView` описывает сущность и связанную с ней логику.
class AIAnalyticsView(APIView):
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get` реализует сценарий: get.
    def get(self, request):
        try:
            start_date = _parse_date(request.query_params.get('start'), 'start')
            end_date = _parse_date(request.query_params.get('end'), 'end')
            if end_date is None:
                end_date = timezone.now().date()
            if start_date is None:
                start_date = end_date - timedelta(days=13)

            role_view = request.query_params.get('role_view') or None
            user_id = _parse_optional_int(request.query_params.get('user_id'), 'user_id')
            workspace_id = _parse_optional_int(request.query_params.get('workspace_id'), 'workspace_id')
            project_id = _parse_optional_int(request.query_params.get('project_id'), 'project_id')
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=400)

        try:
            payload = build_ai_analytics_payload(
                user=request.user,
                start_date=start_date,
                end_date=end_date,
                role_view=role_view,
                user_id=user_id,
                workspace_id=workspace_id,
                project_id=project_id,
            )
        except PermissionError as exc:
            return Response({'detail': str(exc)}, status=403)
        except ValueError as exc:
            msg = str(exc)
            if msg == 'project not found':
                return Response({'detail': msg}, status=404)
            return Response({'detail': msg}, status=400)

        return Response(payload)
