from django.core.management.base import BaseCommand

from tasks.models import TaskAutomationRule
from tasks.services import run_overdue_automation_for_workspace


# Summary: Класс `Command` запускает overdue-автоматизации по всем workspace с правилами.
class Command(BaseCommand):
    help = 'Run task automation rules with trigger=task_overdue for all workspaces'

    # Summary: Функция `handle` выполняет запуск automation-правил.
    def handle(self, *args, **options):
        ws_ids = (
            TaskAutomationRule.objects
            .filter(trigger='task_overdue', is_active=True)
            .values_list('workspace_id', flat=True)
            .distinct()
        )
        total_checked = 0
        total_matched = 0
        for ws_id in ws_ids:
            res = run_overdue_automation_for_workspace(int(ws_id))
            total_checked += int(res.get('checked') or 0)
            total_matched += int(res.get('matched_tasks') or 0)
        self.stdout.write(self.style.SUCCESS(
            f'Automation done: checked={total_checked}, matched_tasks={total_matched}'
        ))
