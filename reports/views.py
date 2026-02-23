from datetime import timedelta

from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.http import HttpResponse

from tasks.models import Task
from projects.models import Project
from chat.models import ChatMember, Message
from django.db.models import Q
from django.db.models import Count
from django.db.models.functions import TruncDate

from .exporters import ExportPayload, export_report, normalize_export_format
from workspaces.role_permissions import has_workspace_permission


# Summary: Служебная функция `_workspace_ids_for_member` выполняет внутренний шаг обработки данных.
def _workspace_ids_for_member(user):
    return list(
        Project.objects
        .filter(members__user=user, members__is_active=True)
        .values_list('workspace_id', flat=True)
        .distinct()
    )


# Summary: Служебная функция `_allowed_workspace_ids` выполняет внутренний шаг обработки данных.
def _allowed_workspace_ids(user, code: str):
    return [int(x) for x in _workspace_ids_for_member(user) if has_workspace_permission(user, int(x), code)]


# Summary: Класс `SummaryView` описывает сущность и связанную с ней логику.
class SummaryView(APIView):
    permission_classes = [IsAuthenticated]

    # Summary: Функция `get` реализует сценарий: get.
    def get(self, request):
        project_id = request.query_params.get('project_id')
        workspace_id = request.query_params.get('workspace_id')
        workspace_id_int = None
        if workspace_id not in (None, ''):
            try:
                workspace_id_int = int(workspace_id)
            except Exception:
                return Response({'detail': 'workspace_id must be integer'}, status=400)
        allowed_ws = set(_allowed_workspace_ids(request.user, 'reports.view'))
        if not allowed_ws:
            return Response({'detail': 'Недостаточно прав для просмотра аналитики'}, status=403)

        project_ws_id = None
        if project_id:
            project_ws_id = (
                Project.objects
                .filter(id=project_id)
                .values_list('workspace_id', flat=True)
                .first()
            )
        if project_ws_id is not None and int(project_ws_id) not in allowed_ws:
            return Response({'detail': 'Недостаточно прав для просмотра выбранного проекта'}, status=403)
        if workspace_id_int is not None and workspace_id_int not in allowed_ws:
            return Response({'detail': 'Недостаточно прав для просмотра выбранного workspace'}, status=403)

        qs = Task.objects.filter(is_deleted=False, project__workspace_id__in=allowed_ws)
        if project_id:
            qs = qs.filter(project_id=project_id)
        if workspace_id:
            qs = qs.filter(project__workspace_id=workspace_id)

        # visibility
        qs = qs.filter(project__members__user=request.user, project__members__is_active=True).distinct()

        now = timezone.now()
        total = qs.count()
        done = qs.filter(status__is_done=True).count()
        overdue = qs.filter(due_at__lt=now, status__is_done=False).count()
        assigned_to_me = qs.filter(assignee_id=request.user.id).count()

        return Response({
            'total_tasks': total,
            'done_tasks': done,
            'overdue_tasks': overdue,
            'assigned_to_me': assigned_to_me,
        })


# Summary: Класс `SearchView` описывает сущность и связанную с ней логику.
class SearchView(APIView):
    """Global search across projects, tasks and messages.

    Visibility:
    - projects/tasks: only where user is a member
    - messages: only in chats where user is a chat member
    """

    permission_classes = [IsAuthenticated]

    # Summary: Функция `get` реализует сценарий: get.
    def get(self, request):
        q = (request.query_params.get('q') or '').strip()
        if not q:
            return Response({'q': '', 'projects': [], 'tasks': [], 'messages': []})

        allowed_project_ws = set(_allowed_workspace_ids(request.user, 'project.view'))
        allowed_task_ws = set(_allowed_workspace_ids(request.user, 'task.view'))
        allowed_chat_ws = set(_allowed_workspace_ids(request.user, 'chat.view'))

        # Projects
        projects = (
            Project.objects
            .filter(members__user=request.user, members__is_active=True)
            .filter(workspace_id__in=allowed_project_ws)
            .filter(Q(key__icontains=q) | Q(name__icontains=q) | Q(description__icontains=q))
            .distinct()
            .order_by('key')[:25]
        )

        # Tasks
        tasks = (
            Task.objects
            .filter(is_deleted=False)
            .filter(project__members__user=request.user, project__members__is_active=True)
            .filter(project__workspace_id__in=allowed_task_ws)
            .filter(Q(title__icontains=q) | Q(description__icontains=q))
            .distinct()
            .order_by('-updated_at')[:50]
        )

        # Messages
        chat_ids = list(ChatMember.objects.filter(user=request.user).values_list('chat_id', flat=True))
        messages = []
        if chat_ids:
            msgs = (
                Message.objects
                .filter(chat_id__in=chat_ids, deleted_at__isnull=True, body__icontains=q, chat__workspace_id__in=allowed_chat_ws)
                .select_related('chat', 'sender')
                .order_by('-created_at')[:50]
            )
            for m in msgs:
                messages.append({
                    'id': m.id,
                    'chat_id': m.chat_id,
                    'sender': (m.sender.username if m.sender else 'System'),
                    'body': m.body,
                    'created_at': m.created_at.isoformat(),
                })

        return Response({
            'q': q,
            'projects': [
                {'id': p.id, 'key': p.key, 'name': p.name}
                for p in projects
            ],
            'tasks': [
                {
                    'id': t.id,
                    'title': t.title,
                    'project_id': t.project_id,
                    'project_key': t.project.key,
                    'status_id': t.status_id,
                    'status_name': t.status.name,
                    'priority': t.priority,
                    'due_at': (t.due_at.isoformat() if t.due_at else None),
                }
                for t in tasks
            ],
            'messages': messages,
        })


# Summary: Класс `ChartsView` описывает сущность и связанную с ней логику.
class ChartsView(APIView):
    """Charts payload for Analytics page.

    If project_id is provided, data is scoped to that project.
    Otherwise aggregates across all projects the user is a member of.

    Returns both simple aggregates and extended datasets:
    - WIP, burndown/burnup, cumulative series
    - Throughput by week
    - SLA on-time by week
    - Lead/Cycle time distributions
    - Activity buckets / heatmaps
    """

    permission_classes = [IsAuthenticated]

    # Summary: Функция `get` реализует сценарий: get.
    def get(self, request):
        project_id = request.query_params.get('project_id')
        workspace_id = request.query_params.get('workspace_id')
        workspace_id_int = None
        if workspace_id not in (None, ''):
            try:
                workspace_id_int = int(workspace_id)
            except Exception:
                return Response({'detail': 'workspace_id must be integer'}, status=400)

        allowed_ws = set(_allowed_workspace_ids(request.user, 'reports.view'))
        if not allowed_ws:
            return Response({'detail': 'Недостаточно прав для просмотра аналитики'}, status=403)

        project_ws_id = None
        if project_id:
            project_ws_id = (
                Project.objects
                .filter(id=project_id)
                .values_list('workspace_id', flat=True)
                .first()
            )
        if project_ws_id is not None and int(project_ws_id) not in allowed_ws:
            return Response({'detail': 'Недостаточно прав для просмотра выбранного проекта'}, status=403)
        if workspace_id_int is not None and workspace_id_int not in allowed_ws:
            return Response({'detail': 'Недостаточно прав для просмотра выбранного workspace'}, status=403)

        now = timezone.now()
        days = int(request.query_params.get('days') or 14)
        days = max(1, min(days, 365))

        task_qs = Task.objects.filter(is_deleted=False, project__workspace_id__in=allowed_ws)
        if project_id:
            task_qs = task_qs.filter(project_id=project_id)
        if workspace_id:
            task_qs = task_qs.filter(project__workspace_id=workspace_id)

        task_qs = task_qs.filter(project__members__user=request.user, project__members__is_active=True).distinct()

        # ---- simple aggregates
        by_status = (
            task_qs.values('status__name')
            .annotate(count=Count('id'))
            .order_by('status__position')
        )

        by_priority = (
            task_qs.values('priority')
            .annotate(count=Count('id'))
            .order_by('priority')
        )

        by_project = (
            task_qs.values('project__key')
            .annotate(count=Count('id'))
            .order_by('-count')[:10]
        )

        # ---- time range
        start_date = (now - timedelta(days=days - 1)).date()
        date_list = [start_date + timedelta(days=i) for i in range(days)]

        created_daily_q = (
            task_qs.filter(created_at__date__gte=start_date)
            .annotate(day=TruncDate('created_at'))
            .values('day')
            .annotate(count=Count('id'))
            .order_by('day')
        )

        completed_daily_q = (
            task_qs.filter(completed_at__isnull=False, completed_at__date__gte=start_date)
            .annotate(day=TruncDate('completed_at'))
            .values('day')
            .annotate(count=Count('id'))
            .order_by('day')
        )

        overdue_daily_q = (
            task_qs.filter(due_at__isnull=False, due_at__date__gte=start_date)
            .exclude(status__is_done=True)
            .filter(due_at__lt=now)
            .annotate(day=TruncDate('due_at'))
            .values('day')
            .annotate(count=Count('id'))
            .order_by('day')
        )

        # Messages per day (only chats the user belongs to)
        chat_ids = list(ChatMember.objects.filter(user=request.user).values_list('chat_id', flat=True))
        msg_qs = Message.objects.filter(chat_id__in=chat_ids, deleted_at__isnull=True)
        if project_id:
            msg_qs = msg_qs.filter(chat__project_id=project_id)
        if workspace_id:
            msg_qs = msg_qs.filter(chat__project__workspace_id=workspace_id)

        msg_daily_q = (
            msg_qs.filter(created_at__date__gte=start_date)
            .annotate(day=TruncDate('created_at'))
            .values('day')
            .annotate(count=Count('id'))
            .order_by('day')
        )

        # Summary: Служебная функция `_daily` выполняет внутренний шаг обработки данных.
        def _daily(rows):
            m = {r['day']: r['count'] for r in rows}
            out = []
            for d in date_list:
                out.append({'day': d.isoformat(), 'count': int(m.get(d, 0) or 0)})
            return out

        created_daily = _daily(created_daily_q)
        completed_daily = _daily(completed_daily_q)
        overdue_daily = _daily(overdue_daily_q)
        messages_daily = _daily(msg_daily_q)

        # ---- project progress snapshot
        proj_qs = Project.objects.filter(members__user=request.user, members__is_active=True).distinct().order_by('key')
        if workspace_id:
            proj_qs = proj_qs.filter(workspace_id=workspace_id)
        if project_id:
            proj_qs = proj_qs.filter(id=project_id)

        projects = []
        for p in proj_qs[:50]:
            p_tasks = task_qs.filter(project=p)
            total = p_tasks.count()
            done = p_tasks.filter(status__is_done=True).count()
            projects.append({'project_id': p.id, 'key': p.key, 'name': p.name, 'total': total, 'done': done})

        # ---- extended aggregates
        # by tag / assignee / author
        tasks_by_tag = (
            task_qs.values('tags__name')
            .annotate(count=Count('id', distinct=True))
            .order_by('-count')
        )
        tasks_by_tag = [
            {'label': r['tags__name'] or 'без тега', 'value': int(r['count'])}
            for r in tasks_by_tag if r['tags__name']
        ][:12]

        tasks_by_author = (
            task_qs.values('author__username')
            .annotate(count=Count('id'))
            .order_by('-count')[:12]
        )

        open_by_assignee = (
            task_qs.filter(status__is_done=False)
            .values('assignee__username')
            .annotate(count=Count('id'))
            .order_by('-count')[:12]
        )

        done_by_assignee = (
            task_qs.filter(status__is_done=True, completed_at__date__gte=start_date)
            .values('assignee__username')
            .annotate(count=Count('id'))
            .order_by('-count')[:12]
        )

        # due buckets snapshot (open tasks)
        open_qs = task_qs.filter(status__is_done=False)
        today = now.date()
        due_buckets = {
            'overdue': 0,
            'today': 0,
            'in_1_3': 0,
            'in_4_7': 0,
            'in_8_14': 0,
            'in_15_plus': 0,
            'no_due': 0,
        }
        for d in open_qs.values_list('due_at', flat=True):
            if not d:
                due_buckets['no_due'] += 1
                continue
            dd = d.date()
            if dd < today:
                due_buckets['overdue'] += 1
            elif dd == today:
                due_buckets['today'] += 1
            else:
                delta = (dd - today).days
                if delta <= 3:
                    due_buckets['in_1_3'] += 1
                elif delta <= 7:
                    due_buckets['in_4_7'] += 1
                elif delta <= 14:
                    due_buckets['in_8_14'] += 1
                else:
                    due_buckets['in_15_plus'] += 1

        # lead/cycle time distributions (completed tasks in range)
        lead_bins = {'0-1': 0, '2-3': 0, '4-7': 0, '8-14': 0, '15-30': 0, '30+': 0}
        cycle_bins = {'0-1': 0, '2-3': 0, '4-7': 0, '8-14': 0, '15-30': 0, '30+': 0, 'no_start': 0}

        comp_iter = (
            task_qs.filter(status__is_done=True, completed_at__isnull=False, completed_at__date__gte=start_date)
            .values('created_at', 'started_at', 'completed_at', 'due_at')
        )
        sla_week_map = {}

        # Summary: Служебная функция `_bin` выполняет внутренний шаг обработки данных.
        def _bin(days_v: int):
            if days_v <= 1:
                return '0-1'
            if days_v <= 3:
                return '2-3'
            if days_v <= 7:
                return '4-7'
            if days_v <= 14:
                return '8-14'
            if days_v <= 30:
                return '15-30'
            return '30+'

        for r in comp_iter:
            ca = r['created_at']
            sa = r['started_at']
            co = r['completed_at']
            du = r['due_at']
            if ca and co:
                ld = max(0, (co - ca).days)
                lead_bins[_bin(ld)] += 1
            if sa and co:
                cd = max(0, (co - sa).days)
                cycle_bins[_bin(cd)] += 1
            else:
                cycle_bins['no_start'] += 1

            # SLA: on-time if due exists and completed <= due
            if du and co:
                # week key = monday of completion week
                wk = (co.date() - timedelta(days=co.date().weekday()))
                x = sla_week_map.setdefault(wk, {'total': 0, 'on_time': 0})
                x['total'] += 1
                if co <= du:
                    x['on_time'] += 1

        # weekly throughput/created/started
        from django.db.models.functions import TruncWeek, ExtractHour, ExtractWeekDay

        completed_week_q = (
            task_qs.filter(status__is_done=True, completed_at__isnull=False, completed_at__date__gte=start_date)
            .annotate(week=TruncWeek('completed_at'))
            .values('week')
            .annotate(count=Count('id'))
            .order_by('week')
        )

        created_week_q = (
            task_qs.filter(created_at__date__gte=start_date)
            .annotate(week=TruncWeek('created_at'))
            .values('week')
            .annotate(count=Count('id'))
            .order_by('week')
        )

        started_week_q = (
            task_qs.filter(started_at__isnull=False, started_at__date__gte=start_date)
            .annotate(week=TruncWeek('started_at'))
            .values('week')
            .annotate(count=Count('id'))
            .order_by('week')
        )

        # Summary: Служебная функция `_week` выполняет внутренний шаг обработки данных.
        def _week(rows):
            return [{'day': r['week'].date().isoformat(), 'count': int(r['count'])} for r in rows]

        throughput_weekly = _week(completed_week_q)
        created_weekly = _week(created_week_q)
        started_weekly = _week(started_week_q)

        # SLA weekly series
        sla_weeks = sorted(sla_week_map.keys())
        sla_weekly = []
        for wk in sla_weeks:
            total_w = sla_week_map[wk]['total']
            on_w = sla_week_map[wk]['on_time']
            rate = (on_w / total_w) if total_w else 0
            sla_weekly.append({'day': wk.isoformat(), 'count': round(rate * 100, 2), 'total': total_w, 'on_time': on_w})

        # WIP daily (open at end of day)
        wip_daily = []
        # pull minimal fields; cap to keep it safe
        t_min = list(task_qs.values('created_at', 'completed_at')[:5000])
        from datetime import datetime, time
        tz = timezone.get_current_timezone()
        for d in date_list:
            end = timezone.make_aware(datetime.combine(d, time.max), tz)
            wip = 0
            for t in t_min:
                ca = t['created_at']
                co = t['completed_at']
                if ca and ca <= end and (co is None or co > end):
                    wip += 1
            wip_daily.append({'day': d.isoformat(), 'count': wip})

        # cumulative created/done
        # Summary: Служебная функция `_cumulative` выполняет внутренний шаг обработки данных.
        def _cumulative(series):
            s = 0
            out = []
            for p in series:
                s += int(p['count'])
                out.append({'day': p['day'], 'count': s})
            return out

        cumulative_created_daily = _cumulative(created_daily)
        cumulative_done_daily = _cumulative(completed_daily)

        # burndown/burnup (scope = cumulative created)
        scope = cumulative_created_daily[-1]['count'] if cumulative_created_daily else 0
        remaining = []
        for i, d in enumerate(date_list):
            done_to_day = cumulative_done_daily[i]['count'] if i < len(cumulative_done_daily) else 0
            created_to_day = cumulative_created_daily[i]['count'] if i < len(cumulative_created_daily) else 0
            rem = max(0, created_to_day - done_to_day)
            remaining.append({'day': d.isoformat(), 'count': rem})

        ideal = []
        if days == 1:
            ideal = [{'day': date_list[0].isoformat(), 'count': remaining[0]['count'] if remaining else 0}]
        else:
            start_rem = remaining[0]['count'] if remaining else 0
            for i, d in enumerate(date_list):
                val = round(start_rem * (1 - (i / (days - 1))))
                ideal.append({'day': d.isoformat(), 'count': max(0, int(val))})

        burnup_done = cumulative_done_daily
        burnup_scope = [{'day': x['day'], 'count': scope} for x in cumulative_created_daily]

        # messages by hour + heatmap
        msgs_hour_q = (
            msg_qs.filter(created_at__date__gte=start_date)
            .annotate(hour=ExtractHour('created_at'))
            .values('hour')
            .annotate(count=Count('id'))
            .order_by('hour')
        )
        msg_hour_map = {int(r['hour'] or 0): int(r['count']) for r in msgs_hour_q}
        messages_by_hour = [{'label': f"{h:02d}", 'value': int(msg_hour_map.get(h, 0))} for h in range(24)]

        heat_q = (
            msg_qs.filter(created_at__date__gte=start_date)
            .annotate(wd=ExtractWeekDay('created_at'), hr=ExtractHour('created_at'))
            .values('wd', 'hr')
            .annotate(count=Count('id'))
        )
        # matrix 7x24, wd: 1..7 (Sun..Sat)
        heat = [[0 for _ in range(24)] for _ in range(7)]
        for r in heat_q:
            wd = int(r['wd'] or 1) - 1
            hr = int(r['hr'] or 0)
            if 0 <= wd < 7 and 0 <= hr < 24:
                heat[wd][hr] = int(r['count'])

        # tasks created/completed by weekday
        cre_wd_q = (
            task_qs.filter(created_at__date__gte=start_date)
            .annotate(wd=ExtractWeekDay('created_at'))
            .values('wd')
            .annotate(count=Count('id'))
        )
        com_wd_q = (
            task_qs.filter(completed_at__isnull=False, completed_at__date__gte=start_date)
            .annotate(wd=ExtractWeekDay('completed_at'))
            .values('wd')
            .annotate(count=Count('id'))
        )
        wd_labels = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat']
        cre_wd_map = {int(r['wd'] or 1): int(r['count']) for r in cre_wd_q}
        com_wd_map = {int(r['wd'] or 1): int(r['count']) for r in com_wd_q}
        created_by_weekday = [{'label': wd_labels[i], 'value': int(cre_wd_map.get(i+1, 0))} for i in range(7)]
        completed_by_weekday = [{'label': wd_labels[i], 'value': int(com_wd_map.get(i+1, 0))} for i in range(7)]

        # lead/cycle time hist charts
        lead_time_hist = [{'label': k, 'value': int(v)} for k, v in lead_bins.items()]
        cycle_time_hist = [{'label': k, 'value': int(v)} for k, v in cycle_bins.items()]

        return Response({
            'days': days,
            'tasks_by_status': [{'label': r['status__name'] or 'None', 'value': int(r['count'])} for r in by_status],
            'tasks_by_priority': [{'label': f"P{r['priority']}", 'value': int(r['count'])} for r in by_priority],
            'tasks_by_project': [{'label': r['project__key'] or '—', 'value': int(r['count'])} for r in by_project],
            'created_daily': created_daily,
            'completed_daily': completed_daily,
            'overdue_daily': overdue_daily,
            'messages_daily': messages_daily,
            'projects': projects,

            # extended
            'tasks_by_tag': tasks_by_tag,
            'tasks_by_author': [{'label': r['author__username'] or '—', 'value': int(r['count'])} for r in tasks_by_author],
            'open_by_assignee': [{'label': r['assignee__username'] or 'unassigned', 'value': int(r['count'])} for r in open_by_assignee],
            'done_by_assignee': [{'label': r['assignee__username'] or 'unassigned', 'value': int(r['count'])} for r in done_by_assignee],

            'wip_daily': wip_daily,
            'cumulative_created_daily': cumulative_created_daily,
            'cumulative_done_daily': cumulative_done_daily,

            'burndown_remaining': remaining,
            'burndown_ideal': ideal,
            'burnup_done': burnup_done,
            'burnup_scope': burnup_scope,

            'throughput_weekly': throughput_weekly,
            'created_weekly': created_weekly,
            'started_weekly': started_weekly,
            'sla_weekly': sla_weekly,

            'due_buckets': due_buckets,
            'lead_time_hist': lead_time_hist,
            'cycle_time_hist': cycle_time_hist,

            'messages_by_hour': messages_by_hour,
            'messages_heatmap': heat,
            'created_by_weekday': created_by_weekday,
            'completed_by_weekday': completed_by_weekday,
        })



# Summary: Класс `ExportView` описывает сущность и связанную с ней логику.
class ExportView(APIView):
    """Export report in docx/xlsx/csv.

    Query params:
      - format: docx|xlsx|csv (default docx)
      - days: int (default 14)
      - project_id: int (optional)
      - workspace_id: int (optional)
    """

    permission_classes = [IsAuthenticated]

    # Summary: Служебная функция `_parse_optional_int` выполняет внутренний шаг обработки данных.
    def _parse_optional_int(self, raw_value, field_name: str):
        if raw_value in (None, ''):
            return None
        try:
            return int(raw_value)
        except Exception:
            raise ValueError(f'{field_name} must be integer')

    # Summary: Служебная функция `_parse_days` выполняет внутренний шаг обработки данных.
    def _parse_days(self, raw_value):
        if raw_value in (None, ''):
            return 14
        try:
            days = int(raw_value)
        except Exception:
            raise ValueError('days must be integer')
        return max(1, min(days, 365))

    # Summary: Служебная функция `_daily` выполняет внутренний шаг обработки данных.
    def _daily(self, rows, date_list):
        mapped = {r['day']: r['count'] for r in rows}
        return [{'day': d.isoformat(), 'count': int(mapped.get(d, 0) or 0)} for d in date_list]

    # Summary: Функция `get` реализует сценарий: get.
    def get(self, request):
        try:
            fmt = normalize_export_format(request.query_params.get('format') or 'docx')
            project_id = self._parse_optional_int(request.query_params.get('project_id'), 'project_id')
            workspace_id = self._parse_optional_int(request.query_params.get('workspace_id'), 'workspace_id')
            days = self._parse_days(request.query_params.get('days'))
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=400)

        now = timezone.now()
        allowed_ws_set = set(_allowed_workspace_ids(request.user, 'reports.export'))
        if not allowed_ws_set:
            return Response({'detail': 'Недостаточно прав для экспорта отчетов'}, status=403)
        if workspace_id is not None and workspace_id not in allowed_ws_set:
            return Response({'detail': 'Недостаточно прав для экспорта отчета в выбранном workspace'}, status=403)

        project_ws_id = None
        if project_id is not None:
            project_ws_id = (
                Project.objects
                .filter(id=project_id)
                .values_list('workspace_id', flat=True)
                .first()
            )
            if project_ws_id is None:
                return Response({'detail': 'project not found'}, status=404)
            if int(project_ws_id) not in allowed_ws_set:
                return Response({'detail': 'Недостаточно прав для экспорта отчета по этому проекту'}, status=403)

        task_qs = Task.objects.filter(is_deleted=False, project__workspace_id__in=allowed_ws_set)
        if project_id is not None:
            task_qs = task_qs.filter(project_id=project_id)
        if workspace_id is not None:
            task_qs = task_qs.filter(project__workspace_id=workspace_id)

        # visibility: only projects where user is a member
        task_qs = task_qs.filter(project__members__user=request.user, project__members__is_active=True).distinct()

        total = task_qs.count()
        done = task_qs.filter(status__is_done=True).count()
        overdue = task_qs.filter(due_at__lt=now, status__is_done=False).count()
        assigned_to_me = task_qs.filter(assignee_id=request.user.id).count()

        tasks = (
            task_qs.select_related('project', 'status', 'assignee')
            .order_by('-updated_at')[:2000]
        )
        task_rows = [{
            'id': tsk.id,
            'project_key': getattr(tsk.project, 'key', ''),
            'title': tsk.title,
            'status': getattr(tsk.status, 'name', ''),
            'priority': tsk.priority,
            'assignee': (tsk.assignee.username if tsk.assignee else ''),
            'due_at': (tsk.due_at.isoformat() if tsk.due_at else ''),
            'created_at': (tsk.created_at.isoformat() if tsk.created_at else ''),
            'completed_at': (tsk.completed_at.isoformat() if tsk.completed_at else ''),
        } for tsk in tasks]

        by_status_q = (
            task_qs.values('status__name')
            .annotate(count=Count('id'))
            .order_by('status__position')
        )
        by_priority_q = (
            task_qs.values('priority')
            .annotate(count=Count('id'))
            .order_by('priority')
        )

        start_date = (now - timedelta(days=days - 1)).date()
        date_list = [start_date + timedelta(days=i) for i in range(days)]

        created_daily_q = (
            task_qs.filter(created_at__date__gte=start_date)
            .annotate(day=TruncDate('created_at'))
            .values('day')
            .annotate(count=Count('id'))
            .order_by('day')
        )
        completed_daily_q = (
            task_qs.filter(completed_at__isnull=False, completed_at__date__gte=start_date)
            .annotate(day=TruncDate('completed_at'))
            .values('day')
            .annotate(count=Count('id'))
            .order_by('day')
        )
        overdue_daily_q = (
            task_qs.filter(due_at__isnull=False, due_at__date__gte=start_date)
            .exclude(status__is_done=True)
            .filter(due_at__lt=now)
            .annotate(day=TruncDate('due_at'))
            .values('day')
            .annotate(count=Count('id'))
            .order_by('day')
        )

        chat_ids = list(ChatMember.objects.filter(user=request.user).values_list('chat_id', flat=True))
        msg_qs = Message.objects.filter(chat_id__in=chat_ids, deleted_at__isnull=True)
        if project_id is not None:
            msg_qs = msg_qs.filter(chat__project_id=project_id)
        if workspace_id is not None:
            msg_qs = msg_qs.filter(chat__project__workspace_id=workspace_id)
        msg_daily_q = (
            msg_qs.filter(created_at__date__gte=start_date)
            .annotate(day=TruncDate('created_at'))
            .values('day')
            .annotate(count=Count('id'))
            .order_by('day')
        )

        charts_data = {
            'tasks_by_status': [{'label': r['status__name'] or 'без статуса', 'value': int(r['count'])} for r in by_status_q],
            'tasks_by_priority': [{'label': str(r['priority']), 'value': int(r['count'])} for r in by_priority_q],
            'created_daily': self._daily(created_daily_q, date_list),
            'completed_daily': self._daily(completed_daily_q, date_list),
            'overdue_daily': self._daily(overdue_daily_q, date_list),
            'messages_daily': self._daily(msg_daily_q, date_list),
        }

        payload = ExportPayload(
            summary={
                'total_tasks': total,
                'done_tasks': done,
                'overdue_tasks': overdue,
                'assigned_to_me': assigned_to_me,
                'period_days': days,
            },
            tasks=task_rows,
            meta={
                'generated_at': now.isoformat(),
                'project_id': project_id,
                'workspace_id': workspace_id,
            },
            charts=charts_data,
        )

        content, content_type, filename = export_report(payload, fmt)
        resp = HttpResponse(content, content_type=content_type)
        resp['Content-Disposition'] = f'attachment; filename="{filename}"'
        resp['Cache-Control'] = 'no-store'
        return resp
