from .settings import *  # noqa


DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}

PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.MD5PasswordHasher',
]

CHANNEL_LAYERS = {
    'default': {'BACKEND': 'channels.layers.InMemoryChannelLayer'}
}


class DisableMigrations(dict):
    """Map every app to no migrations in sqlite test environment."""

    # Summary: Treat all app labels as present to force __getitem__ resolution.
    def __contains__(self, item):
        return True

    # Summary: Disable migrations for any app by returning None module.
    def __getitem__(self, item):
        return None


MIGRATION_MODULES = DisableMigrations()
