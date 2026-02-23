from django.core.management.base import BaseCommand

from tasks.models import TaskSLAPolicy
from tasks.services import run_sla_checks_for_workspace


# Summary: Класс `Command` запускает SLA-check по всем workspace с активными SLA-политиками.
class Command(BaseCommand):
    help = 'Run SLA checks for all workspaces with active task SLA policies'

    # Summary: Функция `handle` выполняет запуск SLA-проверок.
    def handle(self, *args, **options):
        ws_ids = (
            TaskSLAPolicy.objects
            .filter(is_active=True)
            .values_list('workspace_id', flat=True)
            .distinct()
        )
        total_checked = 0
        total_warnings = 0
        total_breaches = 0
        for ws_id in ws_ids:
            res = run_sla_checks_for_workspace(int(ws_id))
            total_checked += int(res.get('checked') or 0)
            total_warnings += int(res.get('warnings') or 0)
            total_breaches += int(res.get('breaches') or 0)
        self.stdout.write(self.style.SUCCESS(
            f'SLA done: checked={total_checked}, warnings={total_warnings}, breaches={total_breaches}'
        ))
