"""WebSocket URL routing.

We keep all WS routes in one place so ASGI can include both chat and
notifications.
"""

from chat.routing import websocket_urlpatterns as chat_ws

try:
    from notifications.routing import websocket_urlpatterns as notif_ws
except Exception:
    notif_ws = []


websocket_urlpatterns = [*chat_ws, *notif_ws]
