from __future__ import annotations

from django import forms
from django.contrib.auth import get_user_model
import json
from zoneinfo import ZoneInfo


User = get_user_model()


# Summary: Класс `RegisterForm` описывает сущность и связанную с ней логику.
class RegisterForm(forms.ModelForm):
    password1 = forms.CharField(label="Password", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Repeat password", widget=forms.PasswordInput)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "username")

    # Summary: Служебная функция `__init__` выполняет внутренний шаг обработки данных.
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # UI classes
        for f in self.fields.values():
            base = {"class": "input"}
            if f.widget.__class__.__name__ in ("PasswordInput",):
                base["autocomplete"] = "new-password"
            f.widget.attrs.update(base)

        self.fields["email"].widget.attrs.update({"placeholder": "name@company.com"})
        self.fields["username"].widget.attrs.update({"placeholder": "username"})
        self.fields["first_name"].widget.attrs.update({"placeholder": "First name"})
        self.fields["last_name"].widget.attrs.update({"placeholder": "Last name"})
        self.fields["password1"].widget.attrs.update({"placeholder": "••••••••"})
        self.fields["password2"].widget.attrs.update({"placeholder": "••••••••"})

    # Summary: Функция `clean` реализует сценарий: clean.
    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("password1")
        p2 = cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            raise forms.ValidationError("Passwords do not match.")
        return cleaned

    # Summary: Функция `save` реализует сценарий: save.
    def save(self, commit: bool = True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


# Summary: Класс `SettingsForm` описывает сущность и связанную с ней логику.
class SettingsForm(forms.ModelForm):
    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = User
        fields = (
            'language', 'theme', 'timezone',
            'theme_custom_enabled', 'theme_custom',
            'compact_mode', 'enable_glow',
            'notify_chat', 'notify_tasks', 'notify_mentions',
        )

    # Summary: Служебная функция `__init__` выполняет внутренний шаг обработки данных.
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # UI classes
        for name, f in self.fields.items():
            if f.widget.__class__.__name__ in ('Select',):
                f.widget.attrs.update({'class': 'input'})
            elif f.widget.__class__.__name__ in ('CheckboxInput',):
                # custom switches in template
                pass
            else:
                f.widget.attrs.update({'class': 'input'})

        # theme_custom is edited via the custom theme editor; store as JSON in a hidden field.
        if 'theme_custom' in self.fields:
            self.fields['theme_custom'].required = False
            self.fields['theme_custom'].widget = forms.HiddenInput()
            try:
                # Ensure HTML value is JSON, not Python dict repr.
                cur = (self.instance.theme_custom if self.instance and hasattr(self.instance, 'theme_custom') else {}) or {}
                self.initial['theme_custom'] = json.dumps(cur, ensure_ascii=False)
            except Exception:
                self.initial['theme_custom'] = '{}'

    # Summary: Функция `clean_theme_custom` реализует сценарий: clean theme custom.
    def clean_theme_custom(self):
        raw = self.cleaned_data.get('theme_custom')
        if raw in (None, ''):
            return {}
        # When coming from Django's JSONField widget, `raw` may already be a dict.
        if isinstance(raw, dict):
            data = raw
        else:
            import json
            try:
                data = json.loads(str(raw))
            except Exception:
                data = {}

        if not isinstance(data, dict):
            return {}

        allowed = {
            'bg', 'bg2', 'surface', 'stroke', 'stroke2',
            'text', 'muted',
            'primary', 'cyan', 'success', 'warn', 'danger',
            'shadow', 'radius', 'radius2', 'blur',
        }

        # Basic sanitization: keep only allowed keys and safe string values.
        import re

        # Summary: Функция `is_safe_value` реализует сценарий: is safe value.
        def is_safe_value(v: str) -> bool:
            if not isinstance(v, str):
                return False
            v = v.strip()
            if not v or len(v) > 64:
                return False
            if re.fullmatch(r"#[0-9a-fA-F]{3,8}", v):
                return True
            if re.fullmatch(r"rgba?\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}(\s*,\s*(0|1|0?\.\d+))?\s*\)", v):
                return True
            if re.fullmatch(r"\d{1,3}px", v):
                return True
            # Very restricted shadow (box-shadow-like):
            #   "0 18px 60px rgba(0,0,0,.45)" or with px/spaces.
            if re.fullmatch(
                r"-?\d{1,3}(?:px)?\s+-?\d{1,3}(?:px)?\s+\d{1,3}(?:px)?\s+rgba?\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}(?:\s*,\s*(?:0|1|0?\.\d+|\.\d+))?\s*\)",
                v,
            ):
                return True
            return False
        cleaned = {}
        for k, v in data.items():
            if k not in allowed:
                continue
            if not isinstance(v, str):
                continue
            v = v.strip()
            if not is_safe_value(v):
                continue
            cleaned[k] = v
        return cleaned

    # Summary: Функция `clean_timezone` реализует сценарий: clean timezone.
    def clean_timezone(self):
        tz = (self.cleaned_data.get('timezone') or '').strip() or 'UTC'
        if len(tz) > 64:
            raise forms.ValidationError('Часовой пояс слишком длинный.')
        try:
            ZoneInfo(tz)
        except Exception as exc:
            raise forms.ValidationError('Некорректный часовой пояс (например: UTC, Europe/Moscow).') from exc
        return tz
