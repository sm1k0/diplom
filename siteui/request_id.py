from __future__ import annotations

from contextvars import ContextVar
import logging


_REQUEST_ID: ContextVar[str] = ContextVar('request_id', default='-')


# Summary: Функция `set_request_id` реализует сценарий: set request id.
def set_request_id(value: str) -> None:
    _REQUEST_ID.set(str(value or '-'))


# Summary: Функция `get_request_id` реализует сценарий: get request id.
def get_request_id() -> str:
    return _REQUEST_ID.get()


# Summary: Класс `RequestIdFilter` описывает сущность и связанную с ней логику.
class RequestIdFilter(logging.Filter):
    # Summary: Функция `filter` реализует сценарий: filter.
    def filter(self, record):
        record.request_id = get_request_id()
        return True

