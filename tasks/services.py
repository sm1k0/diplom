from __future__ import annotations

from collections import defaultdict, deque
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional

from django.db import transaction
from django.utils import timezone

from notifications.services import create_and_push, notify_mentions

from .models import (
    Epic,
    Sprint,
    Task,
    TaskAutomationRule,
    TaskBlockEvent,
    TaskComment,
    TaskDependency,
    TaskSLAEvent,
    TaskSLAPolicy,
    TaskStatusHistory,
)


# Summary: Служебная функция `_safe_int` преобразует значение к целому числу.
def _safe_int(value, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return int(default)


# Summary: Служебная функция `_workspace_id_for_task` возвращает workspace задачи.
def _workspace_id_for_task(task: Task) -> Optional[int]:
    try:
        return int(task.project.workspace_id)
    except Exception:
        return None


# Summary: Функция `create_status_history` сохраняет переход статуса задачи.
def create_status_history(task: Task, from_status_id: Optional[int], to_status_id: Optional[int], changed_by_id: Optional[int]):
    if not task or not to_status_id:
        return None
    return TaskStatusHistory.objects.create(
        task_id=task.id,
        from_status_id=from_status_id,
        to_status_id=to_status_id,
        changed_by_id=changed_by_id,
    )


# Summary: Служебная функция `_match_json_condition` проверяет условия JSON-политики.
def _match_json_condition(task: Task, conditions: Dict[str, Any], extra: Optional[Dict[str, Any]] = None) -> bool:
    cond = conditions or {}
    ex = extra or {}

    if cond.get('project_id') and int(cond.get('project_id')) != int(task.project_id):
        return False
    if cond.get('status_id') and int(cond.get('status_id')) != int(task.status_id):
        return False
    if cond.get('assignee_id') and int(cond.get('assignee_id')) != int(task.assignee_id or 0):
        return False
    if cond.get('epic_id') and int(cond.get('epic_id')) != int(task.epic_id or 0):
        return False
    if cond.get('sprint_id') and int(cond.get('sprint_id')) != int(task.sprint_id or 0):
        return False
    if cond.get('priority_gte') and int(task.priority or 0) < int(cond.get('priority_gte') or 0):
        return False

    allowed_types = cond.get('task_type_in') or []
    if isinstance(allowed_types, str):
        allowed_types = [allowed_types]
    if allowed_types and str(task.task_type or '') not in {str(x) for x in allowed_types}:
        return False

    if cond.get('overdue_only'):
        now = ex.get('now') or timezone.now()
        if not task.due_at or task.due_at >= now or bool(getattr(task.status, 'is_done', False)):
            return False

    return True


# Summary: Служебная функция `_get_matching_sla_policy` подбирает SLA-политику под задачу.
def _get_matching_sla_policy(task: Task) -> Optional[TaskSLAPolicy]:
    ws_id = _workspace_id_for_task(task)
    if not ws_id:
        return None
    qs = TaskSLAPolicy.objects.filter(workspace_id=ws_id, is_active=True).order_by('-priority', '-task_type', '-id')
    chosen = None
    for p in qs:
        if p.task_type and str(p.task_type) != str(task.task_type):
            continue
        if p.priority and int(p.priority) != int(task.priority or 0):
            continue
        chosen = p
        break
    return chosen


# Summary: Функция `evaluate_task_sla` оценивает SLA-статус задачи.
def evaluate_task_sla(task: Task, now: Optional[datetime] = None) -> Dict[str, Any]:
    now = now or timezone.now()
    policy = _get_matching_sla_policy(task)
    if not policy:
        return {
            'status': 'no_policy',
            'policy_id': None,
            'warning': False,
            'breach': False,
            'response_deadline': None,
            'resolve_deadline': None,
        }

    created_at = task.created_at or now
    response_deadline = created_at + timedelta(hours=int(policy.response_hours or 0))
    resolve_deadline = created_at + timedelta(hours=int(policy.resolve_hours or 0))

    started_at = task.started_at
    completed_at = task.completed_at
    is_done = bool(getattr(task.status, 'is_done', False) or completed_at)

    response_breach = bool(not started_at and now > response_deadline)
    resolve_breach = bool(not is_done and now > resolve_deadline)
    breach = bool(response_breach or resolve_breach)

    warn_before = max(0, int(policy.warn_before_hours or 0))
    warning = False
    if not breach and warn_before > 0:
        if not started_at and now >= (response_deadline - timedelta(hours=warn_before)):
            warning = True
        elif not is_done and now >= (resolve_deadline - timedelta(hours=warn_before)):
            warning = True

    status = 'ok'
    if breach:
        status = 'breach'
    elif warning:
        status = 'warning'

    return {
        'status': status,
        'policy_id': int(policy.id),
        'warning': bool(warning),
        'breach': bool(breach),
        'response_deadline': response_deadline,
        'resolve_deadline': resolve_deadline,
        'response_breach': bool(response_breach),
        'resolve_breach': bool(resolve_breach),
    }


# Summary: Служебная функция `_json_safe` рекурсивно приводит данные к JSON-совместимому виду.
def _json_safe(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    return value


# Summary: Служебная функция `_create_sla_event_once` создает SLA-событие без дублей за день.
def _create_sla_event_once(task: Task, policy_id: Optional[int], event_type: str, details: Dict[str, Any]):
    cutoff = timezone.now() - timedelta(hours=24)
    exists = TaskSLAEvent.objects.filter(
        task_id=task.id,
        policy_id=policy_id,
        event_type=event_type,
        created_at__gte=cutoff,
    ).exists()
    if exists:
        return None
    return TaskSLAEvent.objects.create(
        task_id=task.id,
        policy_id=policy_id,
        event_type=event_type,
        details=_json_safe(details or {}),
    )


# Summary: Функция `run_sla_for_task` запускает SLA-проверку по задаче.
def run_sla_for_task(task: Task) -> Dict[str, Any]:
    result = evaluate_task_sla(task)
    if result.get('status') == 'no_policy':
        return result

    policy_id = result.get('policy_id')
    if result.get('warning'):
        _create_sla_event_once(task, policy_id, 'warning', {'sla': result})
    if result.get('breach'):
        _create_sla_event_once(task, policy_id, 'breach', {'sla': result})
        policy = TaskSLAPolicy.objects.filter(id=policy_id).first()
        if policy and policy.auto_escalate_priority:
            new_priority = min(4, int(task.priority or 0) + 1)
            if new_priority != int(task.priority or 0):
                task.priority = new_priority
                task.save(update_fields=['priority', 'updated_at'])
                _create_sla_event_once(task, policy_id, 'escalation', {'priority': new_priority})
                if task.assignee_id:
                    try:
                        create_and_push(
                            user_id=int(task.assignee_id),
                            type_code='sla_breach',
                            title='SLA нарушен: приоритет задачи повышен',
                            payload={'task_id': task.id, 'priority': new_priority},
                        )
                    except Exception:
                        pass
    return result


# Summary: Функция `run_sla_checks_for_workspace` выполняет SLA-проверки всех открытых задач workspace.
def run_sla_checks_for_workspace(workspace_id: int) -> Dict[str, int]:
    tasks = (
        Task.objects
        .select_related('status', 'project')
        .filter(project__workspace_id=workspace_id, is_deleted=False, status__is_done=False)
    )
    total = 0
    warnings = 0
    breaches = 0
    for t in tasks:
        total += 1
        res = run_sla_for_task(t)
        if res.get('warning'):
            warnings += 1
        if res.get('breach'):
            breaches += 1
    return {'checked': total, 'warnings': warnings, 'breaches': breaches}


# Summary: Служебная функция `_apply_rule_actions` применяет действия automation-правила.
def _apply_rule_actions(task: Task, actions: Dict[str, Any], actor_user_id: Optional[int] = None) -> List[str]:
    out = []
    act = actions or {}

    set_priority = act.get('set_priority')
    if set_priority not in (None, ''):
        p = max(1, min(4, _safe_int(set_priority, default=int(task.priority or 1))))
        if int(task.priority or 0) != p:
            task.priority = p
            task.save(update_fields=['priority', 'updated_at'])
            out.append(f'priority={p}')

    assign_user_id = act.get('assign_user_id')
    if assign_user_id not in (None, ''):
        uid = _safe_int(assign_user_id, 0)
        if uid > 0 and int(task.assignee_id or 0) != uid:
            task.assignee_id = uid
            task.save(update_fields=['assignee_id', 'updated_at'])
            out.append(f'assignee={uid}')

    add_comment = str(act.get('add_comment') or '').strip()
    if add_comment:
        TaskComment.objects.create(task_id=task.id, author_id=actor_user_id, body=add_comment)
        try:
            notify_mentions(
                text=add_comment,
                title='Упоминание в автоматическом комментарии',
                payload={'task_id': task.id},
                exclude_user_id=actor_user_id,
            )
        except Exception:
            pass
        out.append('comment')

    block_reason = str(act.get('block_reason') or '').strip()
    if block_reason:
        TaskBlockEvent.objects.create(task_id=task.id, is_blocked=True, reason=block_reason, created_by_id=actor_user_id)
        out.append('blocked')

    notify_assignee = bool(act.get('notify_assignee'))
    if notify_assignee and task.assignee_id:
        try:
            create_and_push(
                user_id=int(task.assignee_id),
                type_code='automation_rule',
                title='Автоматизация: обновление по задаче',
                payload={'task_id': task.id, 'actions': out},
            )
        except Exception:
            pass
        out.append('notify_assignee')

    notify_user_ids = act.get('notify_user_ids') or []
    if isinstance(notify_user_ids, (int, str)):
        notify_user_ids = [notify_user_ids]
    for raw_uid in notify_user_ids:
        uid = _safe_int(raw_uid, 0)
        if uid <= 0:
            continue
        try:
            create_and_push(
                user_id=uid,
                type_code='automation_rule',
                title='Автоматизация: сработало правило',
                payload={'task_id': task.id, 'actions': out},
            )
            out.append(f'notify:{uid}')
        except Exception:
            pass

    return out


# Summary: Функция `apply_automation_rules` применяет подходящие automation-правила к задаче.
def apply_automation_rules(task: Task, trigger: str, actor_user_id: Optional[int] = None, extra: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    ws_id = _workspace_id_for_task(task)
    if not ws_id:
        return []
    rules = (
        TaskAutomationRule.objects
        .filter(workspace_id=ws_id, trigger=str(trigger), is_active=True)
        .order_by('id')
    )
    matched: List[Dict[str, Any]] = []
    for rule in rules:
        if not _match_json_condition(task, rule.conditions or {}, extra=extra):
            continue
        with transaction.atomic():
            actions_done = _apply_rule_actions(task, rule.actions or {}, actor_user_id=actor_user_id)
            rule.last_run_at = timezone.now()
            rule.save(update_fields=['last_run_at', 'updated_at'])
        matched.append({
            'rule_id': int(rule.id),
            'rule_name': rule.name,
            'actions': actions_done,
        })
    return matched


# Summary: Функция `run_overdue_automation_for_workspace` запускает overdue-автоматизации workspace.
def run_overdue_automation_for_workspace(workspace_id: int, actor_user_id: Optional[int] = None) -> Dict[str, Any]:
    now = timezone.now()
    tasks = (
        Task.objects
        .select_related('project', 'status')
        .filter(
            project__workspace_id=workspace_id,
            is_deleted=False,
            due_at__lt=now,
            status__is_done=False,
        )
    )
    checked = 0
    matched = 0
    for task in tasks:
        checked += 1
        res = apply_automation_rules(task, trigger='task_overdue', actor_user_id=actor_user_id, extra={'now': now})
        if res:
            matched += 1
    return {'checked': checked, 'matched_tasks': matched}


# Summary: Служебная функция `_task_duration_days` оценивает длительность задачи в днях.
def _task_duration_days(task_row: Dict[str, Any]) -> int:
    started_at = task_row.get('started_at')
    completed_at = task_row.get('completed_at')
    story_points = _safe_int(task_row.get('story_points') or 0, 0)
    if started_at and completed_at:
        try:
            return max(1, int((completed_at - started_at).days) or 1)
        except Exception:
            pass
    return max(1, story_points or 1)


# Summary: Функция `build_dependency_graph` строит граф зависимостей и критический путь проекта.
def build_dependency_graph(project_id: int) -> Dict[str, Any]:
    tasks = list(
        Task.objects
        .filter(project_id=project_id, is_deleted=False)
        .values('id', 'title', 'priority', 'status_id', 'story_points', 'started_at', 'completed_at')
    )
    deps = list(
        TaskDependency.objects
        .filter(from_task__project_id=project_id, to_task__project_id=project_id)
        .values('id', 'from_task_id', 'to_task_id', 'dependency_type')
    )
    node_ids = {int(t['id']) for t in tasks}
    edges = []
    graph = defaultdict(list)
    indeg = defaultdict(int)
    for d in deps:
        f = int(d['from_task_id'])
        t = int(d['to_task_id'])
        typ = str(d['dependency_type'])
        if f not in node_ids or t not in node_ids:
            continue
        edges.append({'id': int(d['id']), 'from': f, 'to': t, 'type': typ})
        if typ in ('blocks', 'depends_on'):
            graph[f].append(t)
            indeg[t] += 1
            indeg.setdefault(f, indeg.get(f, 0))

    for nid in node_ids:
        indeg.setdefault(nid, 0)

    queue = deque([nid for nid, deg in indeg.items() if deg == 0])
    topo = []
    while queue:
        u = queue.popleft()
        topo.append(u)
        for v in graph.get(u, []):
            indeg[v] -= 1
            if indeg[v] == 0:
                queue.append(v)

    has_cycle = len(topo) != len(node_ids)
    critical_path_task_ids: List[int] = []
    if not has_cycle and topo:
        task_map = {int(t['id']): t for t in tasks}
        dist = {nid: _task_duration_days(task_map[nid]) for nid in topo}
        prev = {nid: None for nid in topo}
        for u in topo:
            for v in graph.get(u, []):
                cand = int(dist[u]) + _task_duration_days(task_map[v])
                if cand > int(dist.get(v, 0)):
                    dist[v] = cand
                    prev[v] = u
        end = max(topo, key=lambda nid: dist.get(nid, 0))
        walk = end
        path = []
        while walk is not None:
            path.append(int(walk))
            walk = prev.get(walk)
        critical_path_task_ids = list(reversed(path))

    return {
        'project_id': int(project_id),
        'nodes': [{'id': int(t['id']), 'title': t['title'], 'priority': int(t['priority'] or 0), 'story_points': int(t.get('story_points') or 0)} for t in tasks],
        'edges': edges,
        'critical_path_task_ids': critical_path_task_ids,
        'has_cycle': bool(has_cycle),
    }


# Summary: Функция `compute_sprint_metrics` считает velocity и burndown по спринту.
def compute_sprint_metrics(sprint: Sprint) -> Dict[str, Any]:
    tasks = list(
        Task.objects
        .filter(sprint_id=sprint.id, is_deleted=False)
        .select_related('status')
        .values('id', 'story_points', 'created_at', 'completed_at', 'status__is_done')
    )
    total_points = sum(max(0, _safe_int(t.get('story_points') or 0, 0)) for t in tasks)
    done_points = sum(
        max(0, _safe_int(t.get('story_points') or 0, 0))
        for t in tasks if bool(t.get('status__is_done')) or bool(t.get('completed_at'))
    )

    start_date = sprint.start_date
    end_date = sprint.end_date
    days = max(1, (end_date - start_date).days + 1)
    date_list = [start_date + timedelta(days=i) for i in range(days)]

    remaining = total_points
    by_date_done = defaultdict(int)
    for t in tasks:
        completed_at = t.get('completed_at')
        if not completed_at:
            continue
        d = completed_at.date()
        if start_date <= d <= end_date:
            by_date_done[d] += max(0, _safe_int(t.get('story_points') or 0, 0))

    burndown = []
    for d in date_list:
        remaining = max(0, remaining - int(by_date_done.get(d, 0)))
        burndown.append({'day': d.isoformat(), 'remaining_points': int(remaining)})

    velocity = 0.0
    if days > 0:
        velocity = round(done_points / days, 3)

    return {
        'sprint_id': int(sprint.id),
        'project_id': int(sprint.project_id),
        'total_points': int(total_points),
        'done_points': int(done_points),
        'velocity_points_per_day': velocity,
        'burndown': burndown,
    }


# Summary: Функция `compute_project_velocity` считает среднюю velocity по последним спринтам проекта.
def compute_project_velocity(project_id: int, last_n: int = 6) -> Dict[str, Any]:
    sprints = list(
        Sprint.objects
        .filter(project_id=project_id)
        .order_by('-start_date', '-id')[: max(1, int(last_n))]
    )
    if not sprints:
        return {'project_id': int(project_id), 'velocity': 0.0, 'items': []}

    items = []
    for s in reversed(sprints):
        m = compute_sprint_metrics(s)
        items.append({
            'sprint_id': int(s.id),
            'name': s.name,
            'velocity_points_per_day': m['velocity_points_per_day'],
            'done_points': m['done_points'],
            'total_points': m['total_points'],
        })

    avg_velocity = round(sum(float(i['velocity_points_per_day']) for i in items) / len(items), 3)
    return {'project_id': int(project_id), 'velocity': avg_velocity, 'items': items}
