from __future__ import annotations

from django.http import JsonResponse
from django.shortcuts import render


# Summary: Служебная функция `_api_request` выполняет внутренний шаг обработки данных.
def _api_request(request) -> bool:
    path = (getattr(request, 'path', '') or '').lower()
    return path.startswith('/api/')


# Summary: Служебная функция `_render_error` выполняет внутренний шаг обработки данных.
def _render_error(request, status_code: int, title: str, message: str):
    if _api_request(request):
        return JsonResponse({'detail': message, 'status_code': status_code}, status=status_code)

    context = {
        'error_code': status_code,
        'error_title': title,
        'error_message': message,
    }
    return render(request, f'siteui/errors/{status_code}.html', context=context, status=status_code)


# Summary: Функция `error_400` реализует сценарий: error 400.
def error_400(request, exception=None):
    return _render_error(request, 400, 'Некорректный запрос', 'Проверьте введенные данные и попробуйте снова.')


# Summary: Функция `error_401` реализует сценарий: error 401.
def error_401(request, exception=None):
    return _render_error(request, 401, 'Требуется авторизация', 'Выполните вход в систему и повторите действие.')


# Summary: Функция `error_403` реализует сценарий: error 403.
def error_403(request, exception=None):
    return _render_error(request, 403, 'Доступ запрещён', 'У вас нет прав для выполнения этого действия.')


# Summary: Функция `error_404` реализует сценарий: error 404.
def error_404(request, exception=None):
    return _render_error(request, 404, 'Страница не найдена', 'Запрошенная страница отсутствует или была перемещена.')


# Summary: Функция `error_405` реализует сценарий: error 405.
def error_405(request, exception=None):
    return _render_error(request, 405, 'Метод не поддерживается', 'Этот HTTP-метод не разрешён для выбранного адреса.')


# Summary: Функция `error_500` реализует сценарий: error 500.
def error_500(request):
    return _render_error(request, 500, 'Ошибка сервера', 'Произошла внутренняя ошибка. Попробуйте позже.')


# Summary: Функция `csrf_failure` реализует сценарий: csrf failure.
def csrf_failure(request, reason=''):
    msg = 'Сессия устарела или CSRF-токен недействителен. Обновите страницу и повторите действие.'
    if reason:
        msg = f'{msg} ({reason})'
    return _render_error(request, 403, 'Ошибка безопасности', msg)
