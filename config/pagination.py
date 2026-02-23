from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


# Summary: Класс `NeoPagePagination` описывает сущность и связанную с ней логику.
class NeoPagePagination(PageNumberPagination):
    """Default UI pagination.

    Optional per-request (via ?page= / ?page_size=).
    """

    page_size = 25
    page_size_query_param = 'page_size'
    max_page_size = 200


# Summary: Класс `OptionalPaginationMixin` описывает сущность и связанную с ней логику.
class OptionalPaginationMixin:
    """Opt-in pagination.

    DRF pagination changes response shape from list -> {count,next,previous,results}.
    To avoid breaking existing UI calls, we paginate only when the client
    explicitly passes ?page= or ?page_size=.
    """

    pagination_class = NeoPagePagination

    # Summary: Функция `list` реализует сценарий: list.
    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())

        wants_pagination = (
            'page' in request.query_params
            or 'page_size' in request.query_params
        )

        if wants_pagination:
            page = self.paginate_queryset(queryset)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
