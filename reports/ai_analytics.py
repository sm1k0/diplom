from __future__ import annotations

import math
import re
from collections import defaultdict
from datetime import date, timedelta
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from django.contrib.auth import get_user_model
from django.db.models import Q

from projects.models import Project, ProjectMember
from tasks.models import Task, TaskComment, TaskStatus
from workspaces.models import WorkspaceMember
from workspaces.role_permissions import has_workspace_permission

User = get_user_model()


ROLE_LEVELS = {
    'user': 1,
    'lead': 2,
    'admin': 3,
    'owner': 4,
}

DEFAULT_COMPONENT_WEIGHTS = {
    'impact': 0.30,
    'reliability': 0.20,
    'quality': 0.20,
    'flow': 0.15,
    'collaboration': 0.10,
    'initiative': 0.05,
}

MODEL_LEVEL_MISSING_FIELDS = [
    'status_history',
    'blocked_events',
    'task_relations',
    'story_points',
    'task_type',
    'sprints',
    'epics',
]


# Summary: Служебная функция `_clamp` выполняет внутренний шаг обработки данных.
def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, float(value)))


# Summary: Служебная функция `_safe_div` выполняет внутренний шаг обработки данных.
def _safe_div(a: float, b: float) -> float:
    if not b:
        return 0.0
    return float(a) / float(b)


# Summary: Служебная функция `_as_date` выполняет внутренний шаг обработки данных.
def _as_date(dt_obj) -> Optional[date]:
    if not dt_obj:
        return None
    try:
        return dt_obj.date()
    except Exception:
        return None


# Summary: Служебная функция `_days_between` выполняет внутренний шаг обработки данных.
def _days_between(start, end) -> Optional[float]:
    if not start or not end:
        return None
    try:
        seconds = (end - start).total_seconds()
        return seconds / 86400.0
    except Exception:
        return None


# Summary: Служебная функция `_mean` выполняет внутренний шаг обработки данных.
def _mean(values: Sequence[float]) -> Optional[float]:
    vals = [float(v) for v in values if v is not None]
    if not vals:
        return None
    return sum(vals) / len(vals)


# Summary: Служебная функция `_score_from_days` выполняет внутренний шаг обработки данных.
def _score_from_days(days_value: Optional[float], good: float, bad: float) -> Optional[float]:
    if days_value is None:
        return None
    if bad <= good:
        return 100.0
    ratio = 1.0 - _clamp((days_value - good) / (bad - good), 0.0, 1.0)
    return 100.0 * ratio


# Summary: Служебная функция `_priority_weight` выполняет внутренний шаг обработки данных.
def _priority_weight(priority: Any) -> float:
    try:
        p = int(priority)
    except Exception:
        p = 2
    mapping = {
        1: 1.30,
        2: 1.00,
        3: 0.80,
        4: 0.60,
    }
    return mapping.get(p, 0.75)


# Summary: Служебная функция `_extract_mentions_count` выполняет внутренний шаг обработки данных.
def _extract_mentions_count(text: str) -> int:
    if not text:
        return 0
    return len(re.findall(r'(^|[^\\w])@([A-Za-z0-9_.-]+)', text))


# Summary: Служебная функция `_normalize_component_weights` выполняет внутренний шаг обработки данных.
def _normalize_component_weights(component_scores: Dict[str, Optional[float]]) -> Dict[str, float]:
    active = {k: DEFAULT_COMPONENT_WEIGHTS[k] for k, v in component_scores.items() if v is not None and k in DEFAULT_COMPONENT_WEIGHTS}
    total = sum(active.values())
    if total <= 0:
        return {}
    return {k: (w / total) for k, w in active.items()}


# Summary: Служебная функция `_component_payload` выполняет внутренний шаг обработки данных.
def _component_payload(name: str, score: Optional[float], evidence: Dict[str, Any], unknown_reason: Optional[str] = None) -> Dict[str, Any]:
    if score is None:
        return {
            'name': name,
            'status': 'unknown',
            'score': None,
            'evidence': evidence,
            'reason': unknown_reason or 'Недостаточно данных',
        }
    return {
        'name': name,
        'status': 'ok',
        'score': round(float(score), 2),
        'evidence': evidence,
    }


# Summary: Служебная функция `_build_user_reasons` выполняет внутренний шаг обработки данных.
def _build_user_reasons(component_scores: Dict[str, Optional[float]], metrics: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    plus: List[str] = []
    minus: List[str] = []

    impact = component_scores.get('impact')
    reliability = component_scores.get('reliability')
    flow = component_scores.get('flow')
    collaboration = component_scores.get('collaboration')
    initiative = component_scores.get('initiative')

    if impact is not None and impact >= 70:
        plus.append(f'Сильный вклад в результат: влияние {impact:.1f}.')
    if reliability is not None and reliability >= 70:
        plus.append(f'Высокая предсказуемость по срокам: в срок {metrics.get("on_time_pct", 0):.1f}%.')
    if flow is not None and flow >= 70:
        plus.append(f'Хорошая скорость потока: цикл {metrics.get("avg_cycle_days", 0):.1f} дн.')
    if collaboration is not None and collaboration >= 70:
        plus.append(f'Активная коллаборация: комментарии {metrics.get("comments_count", 0)}.')
    if initiative is not None and initiative >= 60:
        plus.append(f'Инициативность выше средней: индекс {initiative:.1f}.')

    if impact is not None and impact < 45:
        minus.append(f'Недостаточный вклад по влиянию ({impact:.1f}).')
    if reliability is not None and reliability < 45:
        minus.append(f'Проблемы с надёжностью сроков: просрочка {metrics.get("overdue_open_pct", 0):.1f}%.')
    if flow is not None and flow < 45:
        minus.append(f'Поток нестабилен: цикл {metrics.get("avg_cycle_days", 0):.1f} дн.')
    if collaboration is not None and collaboration < 35:
        minus.append(f'Низкая командная активность: комментарии {metrics.get("comments_count", 0)}.')
    if initiative is not None and initiative < 35:
        minus.append(f'Низкая инициативность: индекс {initiative:.1f}.')

    if not plus:
        plus.append('Стабильное выполнение задач в рамках доступных данных.')
    if not minus:
        minus.append('Критических провалов не обнаружено по доступным метрикам.')
    return plus[:3], minus[:3]


# Summary: Функция `compute_user_utility` реализует сценарий: compute user utility.
def compute_user_utility(
    user_id: int,
    username: str,
    task_rows: Sequence[Dict[str, Any]],
    comment_rows: Sequence[Dict[str, Any]],
    period_start: date,
    period_end: date,
    *,
    has_status_history: bool,
    has_blocked_events: bool,
) -> Dict[str, Any]:
    period_days = max(1, (period_end - period_start).days + 1)
    now_date = period_end
    warnings: List[str] = []
    missing_fields: List[str] = []

    owned_tasks = [t for t in task_rows if int(t.get('owner_id') or 0) == int(user_id)]
    authored_tasks = [t for t in task_rows if int(t.get('author_id') or 0) == int(user_id)]
    merged_tasks_map = {int(t['id']): t for t in owned_tasks}
    for t in authored_tasks:
        merged_tasks_map[int(t['id'])] = t
    user_tasks = list(merged_tasks_map.values())

    done_tasks = [t for t in owned_tasks if bool(t.get('is_done'))]
    open_tasks = [t for t in owned_tasks if not bool(t.get('is_done'))]

    completed_in_period = []
    for t in done_tasks:
        completed_date = _as_date(t.get('completed_at')) or _as_date(t.get('updated_at'))
        if completed_date and period_start <= completed_date <= period_end:
            completed_in_period.append(t)

    # Impact
    impact_score: Optional[float]
    if not owned_tasks and not authored_tasks:
        impact_score = None
    else:
        weighted_total = sum(_priority_weight(t.get('priority')) for t in owned_tasks) or 0.0
        weighted_done = sum(_priority_weight(t.get('priority')) for t in completed_in_period) or 0.0
        high_total = sum(1 for t in owned_tasks if int(t.get('priority') or 99) <= 2)
        high_done = sum(1 for t in completed_in_period if int(t.get('priority') or 99) <= 2)

        weighted_ratio = _safe_div(weighted_done, weighted_total) if weighted_total else 0.0
        done_ratio = _safe_div(len(completed_in_period), len(owned_tasks)) if owned_tasks else 0.0
        key_ratio = _safe_div(high_done, high_total) if high_total else 0.0
        impact_score = 100.0 * (0.55 * weighted_ratio + 0.30 * done_ratio + 0.15 * key_ratio)

    # Reliability
    due_closed = []
    due_deviation_days = []
    for t in completed_in_period:
        due_at = t.get('due_at')
        comp = t.get('completed_at')
        if due_at and comp:
            due_closed.append(t)
            delta_days = _days_between(due_at, comp)
            if delta_days is not None:
                due_deviation_days.append(delta_days)

    on_time_count = 0
    for t in due_closed:
        if t.get('completed_at') and t.get('due_at') and t['completed_at'] <= t['due_at']:
            on_time_count += 1
    on_time_rate = _safe_div(on_time_count, len(due_closed)) if due_closed else None

    overdue_open_count = 0
    for t in open_tasks:
        due_date = _as_date(t.get('due_at'))
        if due_date and due_date < now_date:
            overdue_open_count += 1
    overdue_open_ratio = _safe_div(overdue_open_count, len(open_tasks)) if open_tasks else 0.0

    avg_due_dev = _mean(due_deviation_days)
    rel_parts: List[Tuple[float, float]] = []
    if on_time_rate is not None:
        rel_parts.append((on_time_rate, 0.60))
    rel_parts.append((1.0 - overdue_open_ratio, 0.25))
    if avg_due_dev is not None:
        delay_penalty = _clamp(max(0.0, avg_due_dev) / 7.0, 0.0, 1.0)
        rel_parts.append((1.0 - delay_penalty, 0.15))
    reliability_score = None
    if rel_parts:
        wsum = sum(w for _, w in rel_parts) or 1.0
        reliability_score = 100.0 * sum(v * w for v, w in rel_parts) / wsum
    if on_time_rate is None:
        warnings.append('Недостаточно due/completed данных для точной надёжности сроков.')

    # Quality
    if has_status_history:
        # В текущей модели нет явной истории переходов; даже если флаг включен,
        # полноценный расчет reopen/rework недоступен.
        quality_score = None
        warnings.append('История переходов статусов неполная: метрика качества ограничена.')
    else:
        quality_score = None
        missing_fields.append('status_history')
        warnings.append('Отсутствует история статусов: метрика качества недоступна.')

    # Flow
    lead_days = []
    cycle_days = []
    for t in completed_in_period:
        ld = _days_between(t.get('created_at'), t.get('completed_at'))
        if ld is not None:
            lead_days.append(max(0.0, ld))
        cd = _days_between(t.get('started_at'), t.get('completed_at'))
        if cd is not None:
            cycle_days.append(max(0.0, cd))

    avg_lead = _mean(lead_days)
    avg_cycle = _mean(cycle_days)
    lead_score = _score_from_days(avg_lead, good=3.0, bad=30.0)
    cycle_score = _score_from_days(avg_cycle, good=2.0, bad=21.0)
    wip_avg = _safe_div(len(open_tasks), period_days)
    wip_score = 100.0 * _clamp(1.0 - max(0.0, (wip_avg - 3.0) / 8.0), 0.0, 1.0)

    flow_parts: List[Tuple[float, float]] = []
    if cycle_score is not None:
        flow_parts.append((cycle_score / 100.0, 0.45))
    if lead_score is not None:
        flow_parts.append((lead_score / 100.0, 0.35))
    flow_parts.append((wip_score / 100.0, 0.20))
    if not has_status_history:
        missing_fields.append('status_history')
        warnings.append('Показатели нестабильности потока недоступны без истории статусов.')
    flow_score = None
    if flow_parts:
        wsum = sum(w for _, w in flow_parts) or 1.0
        flow_score = 100.0 * sum(v * w for v, w in flow_parts) / wsum

    # Collaboration
    comments_by_user = [c for c in comment_rows if int(c.get('author_id') or 0) == int(user_id)]
    comments_count = len(comments_by_user)
    mentions_made = sum(int(c.get('mentions_count') or 0) for c in comments_by_user)
    lower_username = str(username or '').lower()
    mentions_received = 0
    if lower_username:
        needle = f'@{lower_username}'
        for c in comment_rows:
            if int(c.get('author_id') or 0) == int(user_id):
                continue
            body = str(c.get('body') or '').lower()
            if needle in body:
                mentions_received += 1
    collaboration_index = comments_count + 0.6 * mentions_made + 0.8 * mentions_received
    collaboration_target = max(2.0, period_days / 5.0)
    collaboration_score = 100.0 * _clamp(_safe_div(collaboration_index, collaboration_target), 0.0, 1.0)

    # Initiative
    created_total = len(authored_tasks)
    created_done = sum(
        1
        for t in authored_tasks
        if bool(t.get('is_done'))
        and (_as_date(t.get('completed_at')) is None or (_as_date(t.get('completed_at')) and period_start <= _as_date(t.get('completed_at')) <= period_end))
    )
    initiative_keywords = (
        'refactor', 'automation', 'tech debt', 'debt', 'docs',
        'рефактор', 'автоматизац', 'техдолг', 'документац',
    )
    initiative_like = 0
    for t in authored_tasks:
        txt = f"{t.get('title') or ''} {t.get('description') or ''}".lower()
        if any(k in txt for k in initiative_keywords):
            initiative_like += 1
    created_done_ratio = _safe_div(created_done, created_total) if created_total else 0.0
    initiative_like_ratio = _safe_div(initiative_like, created_total) if created_total else 0.0
    initiative_score = 100.0 * (
        0.75 * created_done_ratio +
        0.25 * _clamp(initiative_like_ratio * 2.0, 0.0, 1.0)
    )
    if not authored_tasks:
        initiative_score = None

    component_scores: Dict[str, Optional[float]] = {
        'impact': impact_score,
        'reliability': reliability_score,
        'quality': quality_score,
        'flow': flow_score,
        'collaboration': collaboration_score,
        'initiative': initiative_score,
    }
    normalized_weights = _normalize_component_weights(component_scores)
    utility_score = None
    if normalized_weights:
        utility_score = sum((component_scores[name] or 0.0) * w for name, w in normalized_weights.items())

    # Confidence
    core_task_count = len(user_tasks)
    interactions = comments_count + mentions_received + mentions_made
    volume = _clamp((core_task_count / 25.0) * 0.75 + (interactions / 35.0) * 0.25, 0.0, 1.0)
    penalty = 0.0
    if core_task_count < 10:
        penalty += 0.10
    if on_time_rate is None:
        penalty += 0.10
    if not has_status_history:
        penalty += 0.20
    if not has_blocked_events:
        penalty += 0.05
    confidence = _clamp(0.15 + 0.85 * volume - penalty, 0.05, 0.98)
    if core_task_count < 10:
        confidence = min(confidence, 0.40)
    if not has_status_history:
        confidence = min(confidence, 0.65)

    metrics = {
        'owned_tasks': len(owned_tasks),
        'authored_tasks': len(authored_tasks),
        'completed_in_period': len(completed_in_period),
        'on_time_pct': round((on_time_rate or 0.0) * 100.0, 2),
        'overdue_open_pct': round(overdue_open_ratio * 100.0, 2),
        'avg_due_deviation_days': round(avg_due_dev or 0.0, 2),
        'avg_lead_days': round(avg_lead or 0.0, 2),
        'avg_cycle_days': round(avg_cycle or 0.0, 2),
        'wip_avg': round(wip_avg, 3),
        'comments_count': comments_count,
        'mentions_made': mentions_made,
        'mentions_received': mentions_received,
    }
    plus, minus = _build_user_reasons(component_scores, metrics)

    return {
        'user_id': int(user_id),
        'username': username,
        'utility_score': round(utility_score, 2) if utility_score is not None else None,
        'confidence': round(confidence, 3),
        'components': {
            'impact': _component_payload('impact', impact_score, {
                'completed_in_period': len(completed_in_period),
                'owned_tasks': len(owned_tasks),
            }),
            'reliability': _component_payload('reliability', reliability_score, {
                'on_time_pct': metrics['on_time_pct'],
                'overdue_open_pct': metrics['overdue_open_pct'],
                'avg_due_deviation_days': metrics['avg_due_deviation_days'],
            }),
            'quality': _component_payload('quality', quality_score, {
                'reopen_rate': None,
                'rework_ratio': None,
            }, unknown_reason='Нет истории статусов'),
            'flow': _component_payload('flow', flow_score, {
                'avg_lead_days': metrics['avg_lead_days'],
                'avg_cycle_days': metrics['avg_cycle_days'],
                'wip_avg': metrics['wip_avg'],
                'thrashing': None,
            }),
            'collaboration': _component_payload('collaboration', collaboration_score, {
                'comments_count': metrics['comments_count'],
                'mentions_made': metrics['mentions_made'],
                'mentions_received': metrics['mentions_received'],
            }),
            'initiative': _component_payload('initiative', initiative_score, {
                'created_done_ratio': round(created_done_ratio, 3),
                'initiative_like_ratio': round(initiative_like_ratio, 3),
            }, unknown_reason='Недостаточно авторских задач'),
        },
        'metrics': metrics,
        'top_plus_reasons': plus,
        'top_minus_reasons': minus,
        'warnings': list(dict.fromkeys(warnings)),
        'missing_fields': list(dict.fromkeys(missing_fields)),
    }


# Summary: Служебная функция `_allowed_workspace_ids` выполняет внутренний шаг обработки данных.
def _allowed_workspace_ids(user) -> List[int]:
    ws_ids = list(
        Project.objects
        .filter(members__user=user, members__is_active=True)
        .values_list('workspace_id', flat=True)
        .distinct()
    )
    out = []
    for ws_id in ws_ids:
        if has_workspace_permission(user, int(ws_id), 'ai.analytics.view'):
            out.append(int(ws_id))
    return out


# Summary: Служебная функция `_resolve_scope` выполняет внутренний шаг обработки данных.
def _resolve_scope(user, workspace_id: Optional[int], project_id: Optional[int]) -> Tuple[List[int], List[int]]:
    allowed_ws = set(_allowed_workspace_ids(user))
    if not allowed_ws:
        raise PermissionError('Недостаточно прав для просмотра AI аналитики')

    if workspace_id is not None and int(workspace_id) not in allowed_ws:
        raise PermissionError('Недостаточно прав для выбранного workspace')

    projects_qs = (
        Project.objects
        .filter(workspace_id__in=allowed_ws, members__user=user, members__is_active=True)
        .distinct()
    )
    if workspace_id is not None:
        projects_qs = projects_qs.filter(workspace_id=int(workspace_id))

    if project_id is not None:
        project = Project.objects.filter(id=int(project_id)).values('id', 'workspace_id').first()
        if not project:
            raise ValueError('project not found')
        if int(project['workspace_id']) not in allowed_ws:
            raise PermissionError('Недостаточно прав для выбранного проекта')
        projects_qs = projects_qs.filter(id=int(project_id))
        if not projects_qs.exists():
            raise PermissionError('Недостаточно прав для выбранного проекта')

    project_ids = list(projects_qs.values_list('id', flat=True))
    scoped_ws_ids = list(projects_qs.values_list('workspace_id', flat=True).distinct())
    if workspace_id is not None and not scoped_ws_ids:
        scoped_ws_ids = [int(workspace_id)]
    return [int(x) for x in scoped_ws_ids], [int(x) for x in project_ids]


# Summary: Служебная функция `_resolve_actor_role` выполняет внутренний шаг обработки данных.
def _resolve_actor_role(user, workspace_ids: Sequence[int], project_ids: Sequence[int]) -> str:
    if not workspace_ids and not project_ids:
        return 'user'

    ws_roles = (
        WorkspaceMember.objects
        .filter(user=user, is_active=True, workspace_id__in=list(workspace_ids))
        .select_related('role')
    )
    ws_level = 0
    for wm in ws_roles:
        role_code = str(getattr(wm.role, 'code', '') or '').lower()
        if role_code == 'owner':
            ws_level = max(ws_level, ROLE_LEVELS['owner'])
        elif role_code == 'admin':
            ws_level = max(ws_level, ROLE_LEVELS['admin'])
        else:
            ws_level = max(ws_level, ROLE_LEVELS['user'])
    if ws_level >= ROLE_LEVELS['owner']:
        return 'owner'
    if ws_level >= ROLE_LEVELS['admin']:
        return 'admin'

    lead_exists = (
        ProjectMember.objects
        .filter(user=user, is_active=True, project_id__in=list(project_ids), role__code='manager')
        .exists()
    )
    if lead_exists:
        return 'lead'
    return 'user'


# Summary: Служебная функция `_normalize_role_view` выполняет внутренний шаг обработки данных.
def _normalize_role_view(actor_role: str, requested_role: Optional[str]) -> str:
    actor = str(actor_role or 'user').lower()
    requested = str(requested_role or actor).lower()
    if requested not in ROLE_LEVELS:
        raise ValueError('role_view must be owner|admin|lead|user')
    if ROLE_LEVELS.get(requested, 0) > ROLE_LEVELS.get(actor, 0):
        raise PermissionError('Недостаточно прав для запрошенного role_view')
    return requested


# Summary: Служебная функция `_build_task_rows` выполняет внутренний шаг обработки данных.
def _build_task_rows(tasks_qs: Iterable[Task]) -> List[Dict[str, Any]]:
    rows = []
    for t in tasks_qs:
        owner_id = int(t.assignee_id or t.author_id or 0)
        rows.append({
            'id': int(t.id),
            'project_id': int(t.project_id),
            'project_key': getattr(t.project, 'key', ''),
            'status_id': int(t.status_id),
            'status_name': getattr(t.status, 'name', ''),
            'priority': int(t.priority or 0),
            'author_id': int(t.author_id or 0),
            'assignee_id': int(t.assignee_id or 0) if t.assignee_id else None,
            'owner_id': owner_id,
            'title': t.title or '',
            'description': t.description or '',
            'is_done': bool(getattr(t.status, 'is_done', False) or bool(t.completed_at)),
            'created_at': t.created_at,
            'updated_at': t.updated_at,
            'started_at': t.started_at,
            'completed_at': t.completed_at,
            'due_at': t.due_at,
        })
    return rows


# Summary: Служебная функция `_build_comment_rows` выполняет внутренний шаг обработки данных.
def _build_comment_rows(comments_qs: Iterable[TaskComment]) -> List[Dict[str, Any]]:
    rows = []
    for c in comments_qs:
        body = c.body or ''
        rows.append({
            'id': int(c.id),
            'task_id': int(c.task_id),
            'author_id': int(c.author_id or 0),
            'body': body,
            'mentions_count': _extract_mentions_count(body),
            'created_at': c.created_at,
        })
    return rows


# Summary: Служебная функция `_aggregate_overview` выполняет внутренний шаг обработки данных.
def _aggregate_overview(user_results: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    if not user_results:
        return {
            'avg_utility_score': 0.0,
            'avg_confidence': 0.0,
            'on_time_pct': 0.0,
            'overdue_pct': 0.0,
            'reopen_pct': 0.0,
            'avg_cycle_days': 0.0,
        }

    util_vals = [r['utility_score'] for r in user_results if r.get('utility_score') is not None]
    conf_vals = [r.get('confidence') or 0.0 for r in user_results]

    completed = sum(int(r.get('metrics', {}).get('completed_in_period') or 0) for r in user_results)
    owned = sum(int(r.get('metrics', {}).get('owned_tasks') or 0) for r in user_results)
    on_time_pct_avg = _mean([float(r.get('metrics', {}).get('on_time_pct') or 0.0) for r in user_results]) or 0.0
    overdue_pct_avg = _mean([float(r.get('metrics', {}).get('overdue_open_pct') or 0.0) for r in user_results]) or 0.0
    avg_cycle_days = _mean([float(r.get('metrics', {}).get('avg_cycle_days') or 0.0) for r in user_results]) or 0.0

    return {
        'avg_utility_score': round(_mean(util_vals) or 0.0, 2),
        'avg_confidence': round(_mean(conf_vals) or 0.0, 3),
        'on_time_pct': round(on_time_pct_avg, 2),
        'overdue_pct': round(overdue_pct_avg, 2),
        'reopen_pct': 0.0,
        'avg_cycle_days': round(avg_cycle_days, 2),
        'completed_total': completed,
        'owned_total': owned,
    }


# Summary: Служебная функция `_build_overview_insights` выполняет внутренний шаг обработки данных.
def _build_overview_insights(overview: Dict[str, Any], warnings: Sequence[str]) -> List[str]:
    insights: List[str] = []
    if overview.get('avg_utility_score', 0) >= 70:
        insights.append('Средний Utility Score находится в зелёной зоне.')
    elif overview.get('avg_utility_score', 0) < 45:
        insights.append('Средний Utility Score низкий: нужен фокус на качестве потока и сроках.')
    else:
        insights.append('Utility Score на среднем уровне: есть пространство для улучшения.')

    if overview.get('overdue_pct', 0) > 25:
        insights.append('Высокая доля просрочек: разгрузите узкие статусы и пересоберите приоритеты.')
    elif overview.get('overdue_pct', 0) < 10:
        insights.append('Просрочки под контролем относительно текущего периода.')

    if overview.get('on_time_pct', 0) < 60:
        insights.append('Закрытие в срок ниже 60%: стоит усилить планирование и декомпозицию.')
    if overview.get('avg_confidence', 0) < 0.45:
        insights.append('Низкая уверенность в расчётах из-за ограниченного объёма/полноты данных.')
    if warnings:
        insights.append('Часть метрик рассчитана с ограничениями: проверьте блок качества данных.')
    return insights[:5]


# Summary: Служебная функция `_build_team_heatmap_section` выполняет внутренний шаг обработки данных.
def _build_team_heatmap_section(
    task_rows: Sequence[Dict[str, Any]],
    user_map: Dict[int, Dict[str, Any]],
) -> Dict[str, Any]:
    open_rows = [t for t in task_rows if not bool(t.get('is_done'))]
    statuses = sorted({str(t.get('status_name') or 'unknown') for t in open_rows})
    if not statuses:
        statuses = ['Нет открытых задач']

    load_by_user = defaultdict(int)
    matrix_map = defaultdict(lambda: defaultdict(int))
    for t in open_rows:
        uid = int(t.get('owner_id') or 0)
        if uid not in user_map:
            continue
        sname = str(t.get('status_name') or 'unknown')
        matrix_map[uid][sname] += 1
        load_by_user[uid] += 1

    sorted_users = sorted(
        [uid for uid in user_map.keys()],
        key=lambda uid: (-load_by_user.get(uid, 0), user_map[uid].get('username', '')),
    )[:20]
    rows = [{'id': int(uid), 'label': user_map[uid].get('username') or f'user#{uid}'} for uid in sorted_users]
    matrix = []
    for uid in sorted_users:
        matrix.append([int(matrix_map[uid].get(col, 0)) for col in statuses])

    bottlenecks_raw = defaultdict(int)
    for t in open_rows:
        bottlenecks_raw[str(t.get('status_name') or 'unknown')] += 1
    bottlenecks = [
        {'status': status, 'count': int(count)}
        for status, count in sorted(bottlenecks_raw.items(), key=lambda x: -x[1])[:5]
    ]

    return {
        'id': 'team_heatmap',
        'title': 'Тепловая карта команды',
        'kind': 'heatmap',
        'rows': rows,
        'cols': [{'id': idx, 'label': name} for idx, name in enumerate(statuses)],
        'matrix': matrix,
        'bottlenecks': bottlenecks,
    }


# Summary: Служебная функция `_build_anomalies_section` выполняет внутренний шаг обработки данных.
def _build_anomalies_section(
    user_results: Sequence[Dict[str, Any]],
    team_heatmap_section: Optional[Dict[str, Any]],
    overview: Dict[str, Any],
) -> Dict[str, Any]:
    items = []
    idx = 1

    if overview.get('overdue_pct', 0) > 30:
        items.append({
            'id': f'anom_{idx}',
            'severity': 'high',
            'title': 'Высокая доля просроченных задач',
            'evidence': {'metric': 'overdue_pct', 'value': overview.get('overdue_pct', 0), 'delta': overview.get('overdue_pct', 0) - 20},
            'affected_users': [],
            'affected_tasks': [],
        })
        idx += 1

    for r in user_results:
        score = r.get('utility_score')
        if score is not None and score < 40:
            items.append({
                'id': f'anom_{idx}',
                'severity': 'med',
                'title': f'Низкая оценка полезности у {r.get("username")}',
                'evidence': {'metric': 'utility_score', 'value': score, 'delta': score - 50},
                'affected_users': [int(r.get('user_id'))],
                'affected_tasks': [],
            })
            idx += 1
        conf = float(r.get('confidence') or 0)
        if conf < 0.30:
            items.append({
                'id': f'anom_{idx}',
                'severity': 'low',
                'title': f'Низкая уверенность оценки у {r.get("username")}',
                'evidence': {'metric': 'confidence', 'value': conf, 'delta': conf - 0.5},
                'affected_users': [int(r.get('user_id'))],
                'affected_tasks': [],
            })
            idx += 1

    if team_heatmap_section:
        for b in (team_heatmap_section.get('bottlenecks') or [])[:2]:
            if int(b.get('count') or 0) < 6:
                continue
            items.append({
                'id': f'anom_{idx}',
                'severity': 'med',
                'title': f'Бутылочное горлышко в статусе "{b.get("status")}"',
                'evidence': {'metric': 'status_backlog', 'value': int(b.get('count') or 0), 'delta': int(b.get('count') or 0) - 5},
                'affected_users': [],
                'affected_tasks': [],
            })
            idx += 1

    return {
        'id': 'anomalies',
        'title': 'Аномалии',
        'kind': 'list',
        'items': items[:20],
    }


# Summary: Служебная функция `_build_forecasts_section` выполняет внутренний шаг обработки данных.
def _build_forecasts_section(
    task_rows: Sequence[Dict[str, Any]],
    project_map: Dict[int, Dict[str, Any]],
    period_start: date,
    period_end: date,
) -> Dict[str, Any]:
    period_days = max(1, (period_end - period_start).days + 1)
    items = []
    has_enough_data = False

    by_project = defaultdict(list)
    for t in task_rows:
        by_project[int(t.get('project_id') or 0)].append(t)

    for pid, rows in by_project.items():
        open_count = sum(1 for t in rows if not bool(t.get('is_done')))
        done_count = 0
        for t in rows:
            if not bool(t.get('is_done')):
                continue
            d = _as_date(t.get('completed_at')) or _as_date(t.get('updated_at'))
            if d and period_start <= d <= period_end:
                done_count += 1
        throughput = _safe_div(done_count, period_days)

        status = 'ok'
        eta_days = None
        eta_date = None
        warning = None
        if done_count < 3 or throughput <= 0.15:
            status = 'insufficient_data'
            warning = 'Недостаточно исторических завершений для устойчивого прогноза.'
        else:
            has_enough_data = True
            eta_days = int(math.ceil(_safe_div(open_count, throughput))) if open_count > 0 else 0
            eta_date = (period_end + timedelta(days=eta_days)).isoformat()

        pr = project_map.get(pid) or {'key': f'P{pid}', 'name': f'Project {pid}'}
        items.append({
            'project_id': pid,
            'project_key': pr.get('key'),
            'project_name': pr.get('name'),
            'open_tasks': open_count,
            'throughput_per_day': round(float(throughput), 3),
            'forecast_status': status,
            'eta_days': eta_days,
            'eta_date': eta_date,
            'warning': warning,
        })

    return {
        'id': 'forecasts',
        'title': 'Прогнозы',
        'kind': 'forecasts',
        'forecast_status': 'ok' if has_enough_data else 'insufficient_data',
        'items': items,
    }


# Summary: Служебная функция `_build_data_quality_section` выполняет внутренний шаг обработки данных.
def _build_data_quality_section(task_rows: Sequence[Dict[str, Any]], user_map: Dict[int, Dict[str, Any]]) -> Dict[str, Any]:
    total = len(task_rows)
    missing_due = sum(1 for t in task_rows if not t.get('due_at'))
    missing_started = sum(1 for t in task_rows if bool(t.get('is_done')) and not t.get('started_at'))
    missing_completed = sum(1 for t in task_rows if bool(t.get('is_done')) and not t.get('completed_at'))
    invalid_priority = sum(1 for t in task_rows if int(t.get('priority') or 0) < 1 or int(t.get('priority') or 0) > 4)

    creator_gaps = defaultdict(int)
    for t in task_rows:
        gaps = 0
        if not t.get('due_at'):
            gaps += 1
        p = int(t.get('priority') or 0)
        if p < 1 or p > 4:
            gaps += 1
        if bool(t.get('is_done')) and not t.get('completed_at'):
            gaps += 1
        if gaps:
            creator_gaps[int(t.get('author_id') or 0)] += gaps

    creators = []
    for uid, cnt in sorted(creator_gaps.items(), key=lambda x: -x[1])[:10]:
        creators.append({
            'user_id': uid,
            'username': (user_map.get(uid) or {}).get('username') or f'user#{uid}',
            'bad_tasks_count': int(cnt),
        })

    recommendations = []
    if total and (missing_due / total) > 0.30:
        recommendations.append('Сделать due_at обязательным для приоритетов P1/P2.')
    if total and (missing_started / max(1, total)) > 0.20:
        recommendations.append('Фиксировать started_at при первом переводе задачи в работу.')
    if total and (missing_completed / max(1, total)) > 0.10:
        recommendations.append('Автоматически проставлять completed_at при переводе в done.')
    if invalid_priority > 0:
        recommendations.append('Нормализовать шкалу priority до диапазона 1..4.')
    recommendations.append('Добавить явную историю переходов статусов для точных quality/flow метрик.')

    return {
        'id': 'data_quality',
        'title': 'Качество данных',
        'kind': 'data_quality',
        'missing': {
            'due_at_missing': missing_due,
            'started_at_missing_done': missing_started,
            'completed_at_missing_done': missing_completed,
            'priority_invalid': invalid_priority,
            'status_history_missing': True,
        },
        'creators_with_gaps': creators,
        'recommendations': recommendations[:8],
    }


# Summary: Служебная функция `_build_next_best_actions_section` выполняет внутренний шаг обработки данных.
def _build_next_best_actions_section(
    overview: Dict[str, Any],
    team_heatmap_section: Optional[Dict[str, Any]],
    data_quality_section: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    actions = []

    if overview.get('overdue_pct', 0) > 20:
        actions.append({
            'action': 'Провести triage всех просроченных задач и пересчитать сроки до конца дня.',
            'expected_effect': 'Снижение overdue% и более предсказуемый план итерации.',
        })
    if overview.get('on_time_pct', 0) < 65:
        actions.append({
            'action': 'Разбить крупные задачи на подзадачи <= 2 дней и ввести контроль WIP лимитов.',
            'expected_effect': 'Рост on_time% и снижение cycle time.',
        })
    if team_heatmap_section and (team_heatmap_section.get('bottlenecks') or []):
        b = team_heatmap_section['bottlenecks'][0]
        actions.append({
            'action': f'Разгрузить статус "{b.get("status")}" через перераспределение исполнителей.',
            'expected_effect': 'Уменьшение очереди в узком месте и ускорение потока.',
        })
    if data_quality_section:
        missing_due = int((data_quality_section.get('missing') or {}).get('due_at_missing') or 0)
        if missing_due > 0:
            actions.append({
                'action': 'Ввести правило: задачи без due_at не переходят в In Progress.',
                'expected_effect': 'Повышение качества прогнозов и reliability score.',
            })
    actions.append({
        'action': 'Зафиксировать policy по комментариям handoff: минимум один контекстный комментарий при передаче задачи.',
        'expected_effect': 'Снижение потерь контекста и рост collaboration score.',
    })
    actions.append({
        'action': 'Добавить в процесс явную историю переходов статусов (status history).',
        'expected_effect': 'Доступность quality/thrashing метрик и рост confidence.',
    })

    return {
        'id': 'next_best_actions',
        'title': 'Следующие действия',
        'kind': 'actions',
        'items': actions[:10],
    }


# Summary: Служебная функция `_build_personal_report_section` выполняет внутренний шаг обработки данных.
def _build_personal_report_section(
    user_result: Dict[str, Any],
    task_rows: Sequence[Dict[str, Any]],
    period_end: date,
) -> Dict[str, Any]:
    user_id = int(user_result.get('user_id'))
    metrics = user_result.get('metrics') or {}
    components = user_result.get('components') or {}

    suggestions = []
    rel = components.get('reliability') or {}
    flow = components.get('flow') or {}
    coll = components.get('collaboration') or {}

    if rel.get('score') is not None and float(rel.get('score') or 0) < 55:
        suggestions.append('Сфокусируйся на задачах с ближайшим due_at: это быстрее поднимет Reliability.')
    if flow.get('score') is not None and float(flow.get('score') or 0) < 55:
        suggestions.append('Снизь параллельность: закрой 1-2 задачи перед стартом новых.')
    if coll.get('score') is not None and float(coll.get('score') or 0) < 45:
        suggestions.append('Добавляй короткие комментарии по handoff и блокерам в задачах.')
    if float(metrics.get('overdue_open_pct') or 0) > 20:
        suggestions.append('Сегодня приоритет: закрыть или перепланировать просроченные задачи.')
    if not suggestions:
        suggestions.append('Держи текущий темп: фокус на задачах с максимальным impact.')

    open_tasks = [
        t for t in task_rows
        if int(t.get('owner_id') or 0) == user_id and not bool(t.get('is_done'))
    ]

    # Summary: Служебная функция `_task_sort_key` выполняет внутренний шаг обработки данных.
    def _task_sort_key(t):
        due = _as_date(t.get('due_at'))
        due_rank = due.toordinal() if due else 999999999
        priority = int(t.get('priority') or 99)
        return (due_rank, priority, int(t.get('id') or 0))

    open_tasks.sort(key=_task_sort_key)
    plan = []
    for t in open_tasks[:8]:
        due = _as_date(t.get('due_at'))
        if due and due < period_end:
            reason = 'Просрочена'
        elif due and due == period_end:
            reason = 'Срок сегодня'
        elif int(t.get('priority') or 99) <= 2:
            reason = 'Высокий приоритет'
        else:
            reason = 'Поддержание потока'
        plan.append({
            'task_id': int(t.get('id')),
            'title': t.get('title') or '',
            'priority': int(t.get('priority') or 0),
            'due_at': t.get('due_at').isoformat() if t.get('due_at') else None,
            'reason': reason,
        })

    return {
        'id': 'personal_report',
        'title': 'Личный отчёт',
        'kind': 'personal',
        'insights': (user_result.get('top_plus_reasons') or [])[:3],
        'suggestions': suggestions[:5],
        'plan': plan,
    }


# Summary: Функция `build_ai_analytics_payload` реализует сценарий: build ai analytics payload.
def build_ai_analytics_payload(
    *,
    user,
    start_date: date,
    end_date: date,
    role_view: Optional[str] = None,
    user_id: Optional[int] = None,
    workspace_id: Optional[int] = None,
    project_id: Optional[int] = None,
) -> Dict[str, Any]:
    if start_date > end_date:
        raise ValueError('start must be <= end')
    if (end_date - start_date).days > 366:
        raise ValueError('date range is too large')

    scoped_ws_ids, scoped_project_ids = _resolve_scope(user, workspace_id=workspace_id, project_id=project_id)
    actor_role = _resolve_actor_role(user, scoped_ws_ids, scoped_project_ids)
    selected_role = _normalize_role_view(actor_role, role_view)

    if user_id is not None and ROLE_LEVELS.get(actor_role, 0) < ROLE_LEVELS['lead']:
        raise PermissionError('Параметр user_id доступен только owner/admin/lead')
    if selected_role == 'user' and user_id is not None and int(user_id) != int(user.id):
        raise PermissionError('В режиме role_view=user доступен только текущий пользователь')

    project_map = {
        int(p['id']): {'key': p['key'], 'name': p['name']}
        for p in Project.objects.filter(id__in=scoped_project_ids).values('id', 'key', 'name')
    }

    tasks_qs = (
        Task.objects
        .filter(is_deleted=False, project_id__in=scoped_project_ids)
        .filter(created_at__date__lte=end_date)
        .filter(Q(completed_at__isnull=True) | Q(completed_at__date__gte=start_date))
        .select_related('status', 'project', 'author', 'assignee')
    )
    task_rows = _build_task_rows(tasks_qs)

    comments_qs = (
        TaskComment.objects
        .filter(task__project_id__in=scoped_project_ids, deleted_at__isnull=True)
        .filter(created_at__date__gte=start_date, created_at__date__lte=end_date)
        .select_related('author', 'task')
    )
    comment_rows = _build_comment_rows(comments_qs)

    member_ids = set(
        ProjectMember.objects
        .filter(project_id__in=scoped_project_ids, is_active=True)
        .values_list('user_id', flat=True)
    )
    for t in task_rows:
        if t.get('owner_id'):
            member_ids.add(int(t['owner_id']))
        if t.get('author_id'):
            member_ids.add(int(t['author_id']))

    user_map = {
        int(u['id']): {'id': int(u['id']), 'username': u['username'], 'email': u.get('email')}
        for u in User.objects.filter(id__in=list(member_ids)).values('id', 'username', 'email')
    }

    if user_id is not None:
        uid = int(user_id)
        if uid not in user_map:
            raise PermissionError('Пользователь user_id не входит в выбранный scope')

    candidate_user_ids = sorted(user_map.keys())
    if not candidate_user_ids:
        candidate_user_ids = [int(user.id)]
        user_map.setdefault(int(user.id), {'id': int(user.id), 'username': getattr(user, 'username', f'user#{user.id}')})

    user_results = []
    for uid in candidate_user_ids:
        if user_id is not None and int(uid) != int(user_id):
            continue
        uname = (user_map.get(uid) or {}).get('username') or f'user#{uid}'
        res = compute_user_utility(
            user_id=uid,
            username=uname,
            task_rows=task_rows,
            comment_rows=comment_rows,
            period_start=start_date,
            period_end=end_date,
            has_status_history=False,
            has_blocked_events=False,
        )
        user_results.append(res)

    if selected_role == 'user':
        target_uid = int(user.id)
        target = next((r for r in user_results if int(r.get('user_id')) == target_uid), None)
        if target is None:
            target = compute_user_utility(
                user_id=target_uid,
                username=(user_map.get(target_uid) or {}).get('username') or getattr(user, 'username', f'user#{target_uid}'),
                task_rows=task_rows,
                comment_rows=comment_rows,
                period_start=start_date,
                period_end=end_date,
                has_status_history=False,
                has_blocked_events=False,
            )
        visible_user_results = [target]
    else:
        visible_user_results = user_results

    warnings = []
    warnings.extend([
        'Нет истории статусов: часть метрик качества недоступна.',
        'Нет событий блокировки: часть метрик надёжности ограничена.',
        'Нет связей задач/эпиков/спринтов: расширенные метрики ограничены.',
    ])
    if len(task_rows) < 10:
        warnings.append('Мало задач за период: confidence ограничен.')
    if not task_rows:
        warnings.append('В выбранном периоде нет данных по задачам.')
    warnings = list(dict.fromkeys(warnings))

    overview = _aggregate_overview(visible_user_results)
    insights = _build_overview_insights(overview, warnings)
    sections = []
    sections.append({
        'id': 'overview',
        'title': 'Обзор',
        'kind': 'overview',
        'kpis': [
            {'id': 'avg_utility_score', 'label': 'средняя оценка полезности', 'value': overview.get('avg_utility_score', 0)},
            {'id': 'on_time_pct', 'label': 'в срок %', 'value': overview.get('on_time_pct', 0)},
            {'id': 'overdue_pct', 'label': 'просрочка %', 'value': overview.get('overdue_pct', 0)},
            {'id': 'reopen_pct', 'label': 'переоткрытия %', 'value': overview.get('reopen_pct', 0)},
            {'id': 'avg_cycle_days', 'label': 'средний цикл (дни)', 'value': overview.get('avg_cycle_days', 0)},
        ],
        'insights': insights,
    })

    team_heatmap = None
    data_quality = None
    if selected_role in ('owner', 'lead'):
        team_heatmap = _build_team_heatmap_section(task_rows=task_rows, user_map=user_map)
        sections.append(team_heatmap)

    if selected_role in ('owner', 'admin', 'lead'):
        sections.append({
            'id': 'user_scores',
            'title': 'Оценки пользователей',
            'kind': 'table',
            'columns': ['пользователь', 'utility_score', 'уверенность', 'компоненты', 'сильные стороны', 'зоны роста'],
            'rows': [
                {
                    'user_id': int(r['user_id']),
                    'user': r['username'],
                    'utility_score': r['utility_score'],
                    'confidence': r['confidence'],
                    'components': {
                        name: ((r.get('components') or {}).get(name) or {}).get('score')
                        for name in ['impact', 'reliability', 'quality', 'flow', 'collaboration', 'initiative']
                    },
                    'top_plus_reasons': r.get('top_plus_reasons') or [],
                    'top_minus_reasons': r.get('top_minus_reasons') or [],
                }
                for r in visible_user_results
            ],
        })
        sections.append(_build_anomalies_section(
            user_results=visible_user_results,
            team_heatmap_section=team_heatmap,
            overview=overview,
        ))

    if selected_role in ('owner', 'lead'):
        sections.append(_build_forecasts_section(
            task_rows=task_rows,
            project_map=project_map,
            period_start=start_date,
            period_end=end_date,
        ))

    if selected_role in ('owner', 'admin'):
        data_quality = _build_data_quality_section(task_rows=task_rows, user_map=user_map)
        sections.append(data_quality)

    if selected_role in ('owner', 'lead'):
        sections.append(_build_next_best_actions_section(
            overview=overview,
            team_heatmap_section=team_heatmap,
            data_quality_section=data_quality,
        ))

    if selected_role == 'user':
        sections.append(_build_personal_report_section(
            user_result=visible_user_results[0],
            task_rows=task_rows,
            period_end=end_date,
        ))

    confidence_global = round(_mean([float(r.get('confidence') or 0.0) for r in visible_user_results]) or 0.0, 3)
    if len(task_rows) < 10:
        confidence_global = min(confidence_global, 0.40)

    timezone_name = getattr(user, 'timezone', None) or 'UTC'
    return {
        'tab': {
            'id': 'ai_analytics',
            'title': 'AI Аналитика',
            'period': {
                'start': start_date.isoformat(),
                'end': end_date.isoformat(),
                'timezone': timezone_name,
            },
            'role_view': selected_role,
            'warnings': warnings,
            'sections': sections,
        },
        'meta': {
            'confidence_global': confidence_global,
            'missing_fields': MODEL_LEVEL_MISSING_FIELDS,
            'data_volume': {
                'tasks': len(task_rows),
                'users': len(user_map),
                'comments': len(comment_rows),
                'history_events': 0,
            },
        },
    }
