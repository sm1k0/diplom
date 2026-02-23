"""ASGI config for config project.

WebSocket auth works in the UI via Django session cookies.
JWT auth is optional (for API clients) and will be used only if the session user
is anonymous.
"""

import os

from channels.auth import AuthMiddlewareStack
from channels.routing import ProtocolTypeRouter, URLRouter
from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

django_asgi_app = get_asgi_application()

from chat.jwt_middleware import OptionalJwtAuthMiddleware
from config.ws_routing import websocket_urlpatterns

# IMPORTANT:
# AuthMiddlewareStack MUST run before OptionalJwtAuthMiddleware.
# Otherwise a pre-set scope['user']=Anonymous can prevent session auth.
application = ProtocolTypeRouter(
    {
        'http': django_asgi_app,
        'websocket': AuthMiddlewareStack(
            OptionalJwtAuthMiddleware(URLRouter(websocket_urlpatterns))
        ),
    }
)
