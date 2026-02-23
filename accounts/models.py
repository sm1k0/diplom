from django.contrib.auth.models import AbstractUser
from django.db import models


# Summary: Класс `User` описывает сущность и связанную с ней логику.
class User(AbstractUser):
    """Custom user to enforce unique email and store profile fields."""

    email = models.EmailField(unique=True)
    avatar_url = models.URLField(blank=True, null=True)

    # UI / user preferences (used in Settings page)
    LANGUAGE_CHOICES = (
        ('ru', 'Русский'),
        ('en', 'English'),
    )
    THEME_CHOICES = (
        ('neo', 'Neo-tech'),
        ('dark', 'Dark'),
        ('light', 'Light'),
        ('custom', 'Custom'),
    )

    language = models.CharField(max_length=10, choices=LANGUAGE_CHOICES, default='ru')
    theme = models.CharField(max_length=16, choices=THEME_CHOICES, default='neo')
    # Custom theme overrides (CSS variables). Used when theme == "custom".
    theme_custom_enabled = models.BooleanField(default=False)
    theme_custom = models.JSONField(default=dict, blank=True)
    compact_mode = models.BooleanField(default=False)
    enable_glow = models.BooleanField(default=True)

    notify_chat = models.BooleanField(default=True)
    notify_tasks = models.BooleanField(default=True)
    notify_mentions = models.BooleanField(default=True)
    timezone = models.CharField(max_length=64, default='UTC')
    twofa_enabled = models.BooleanField(default=False)
    twofa_secret = models.CharField(max_length=64, blank=True, null=True)
    twofa_backup_codes = models.JSONField(default=list, blank=True)

    is_active = models.BooleanField(default=True)

    # Summary: Функция `custom_theme_css` реализует сценарий: custom theme css.
    def custom_theme_css(self) -> str:
        """Return a safe inline CSS vars string like: "--bg:#000;--primary:#fff".

        Applied only when the user selected the custom theme or explicitly enabled overrides.
        """
        use_custom = (self.theme == 'custom') or bool(getattr(self, 'theme_custom_enabled', False))
        if not use_custom:
            return ''

        data = getattr(self, 'theme_custom', None) or {}
        if not isinstance(data, dict):
            return ''

        allowed = {
            'bg', 'bg2', 'surface', 'stroke', 'stroke2',
            'text', 'muted',
            'primary', 'cyan', 'success', 'warn', 'danger',
            'shadow', 'radius', 'radius2', 'blur',
        }

        # Summary: Функция `is_safe_value` реализует сценарий: is safe value.
        def is_safe_value(v: str) -> bool:
            if not isinstance(v, str):
                return False
            v = v.strip()
            if not v or len(v) > 64:
                return False
            # allow: hex colors, rgb/rgba(), numeric px, blur px, shadow strings (constrained)
            import re
            if re.fullmatch(r"#[0-9a-fA-F]{3,8}", v):
                return True
            if re.fullmatch(r"rgba?\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}(\s*,\s*(0|1|0?\.\d+))?\s*\)", v):
                return True
            if re.fullmatch(r"\d{1,3}px", v):
                return True
            # Very restricted shadow. Allow common formats such as:
            #   "0 18px 60px rgba(0,0,0,.45)" or "0px 18px 60px rgba(0, 0, 0, 0.45)"
            # Keep it constrained to avoid CSS injection.
            if re.fullmatch(
                r"-?\d{1,3}(?:px)?\s+-?\d{1,3}(?:px)?\s+\d{1,3}(?:px)?\s+rgba?\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}(?:\s*,\s*(?:0|1|0?\.\d+|\.\d+))?\s*\)",
                v,
            ):
                return True
            return False

        parts = []
        for k, v in data.items():
            if k in allowed and isinstance(v, str) and is_safe_value(v):
                parts.append(f"--{k}:{v.strip()}")
        return ';'.join(parts)

    # Summary: Функция `custom_theme_css_inline` реализует сценарий: custom theme css inline.
    @property
    def custom_theme_css_inline(self) -> str:
        """Template-safe accessor for CSS vars.

        Django templates may treat callables differently depending on context.
        Exposing a property avoids ambiguity and ensures the string is rendered.
        """
        return self.custom_theme_css()

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        db_table = 'users'


# Summary: Класс `UserSession` хранит активные web-сессии пользователя.
class UserSession(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='tracked_sessions')
    session_key = models.CharField(max_length=64, unique=True)
    ip_address = models.CharField(max_length=64, blank=True, null=True)
    user_agent = models.TextField(blank=True, null=True)
    last_seen_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    # Summary: Класс `Meta` описывает метаданные трека сессий.
    class Meta:
        db_table = 'user_sessions'
        indexes = [models.Index(fields=['user', 'is_active']), models.Index(fields=['session_key'])]


# Summary: Класс `LoginEvent` хранит события входа пользователя.
class LoginEvent(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='login_events')
    ip_address = models.CharField(max_length=64, blank=True, null=True)
    user_agent = models.TextField(blank=True, null=True)
    is_new_device = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    # Summary: Класс `Meta` описывает метаданные событий входа.
    class Meta:
        db_table = 'login_events'
        indexes = [models.Index(fields=['user', 'created_at'])]
