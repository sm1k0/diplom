from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from urllib.parse import urlparse
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .security import consume_backup_code, twofa_status_payload, verify_totp_code

User = get_user_model()


# Summary: Класс `UserSerializer` описывает сущность и связанную с ней логику.
class UserSerializer(serializers.ModelSerializer):
    twofa = serializers.SerializerMethodField()

    # Summary: Функция `get_twofa` возвращает публичный статус 2FA пользователя.
    def get_twofa(self, obj):
        return twofa_status_payload(obj)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = User
        fields = (
            'id', 'username', 'email', 'first_name', 'last_name', 'avatar_url',
            # preferences
            'language', 'theme', 'timezone',
            'theme_custom_enabled', 'theme_custom',
            'compact_mode', 'enable_glow',
            'notify_chat', 'notify_tasks', 'notify_mentions',
            'twofa',
        )


# Summary: Класс `UserUpdateSerializer` описывает сущность и связанную с ней логику.
class UserUpdateSerializer(serializers.ModelSerializer):
    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = User
        fields = (
            'first_name', 'last_name', 'avatar_url',
            'language', 'theme', 'timezone',
            'theme_custom_enabled', 'theme_custom',
            'compact_mode', 'enable_glow',
            'notify_chat', 'notify_tasks', 'notify_mentions',
        )

    # Summary: Функция `validate_avatar_url` реализует сценарий: validate avatar url.
    def validate_avatar_url(self, value):
        raw = (value or '').strip()
        if not raw:
            return ''
        parsed = urlparse(raw)
        if parsed.scheme not in ('http', 'https'):
            raise serializers.ValidationError('Разрешены только ссылки http/https.')
        return raw


# Summary: Класс `RegisterSerializer` описывает сущность и связанную с ней логику.
class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    # Summary: Класс `Meta` описывает сущность и связанную с ней логику.
    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name', 'password')

    # Summary: Функция `validate_password` реализует сценарий: validate password.
    def validate_password(self, value):
        validate_password(value)
        return value

    # Summary: Функция `create` реализует сценарий: create.
    def create(self, validated_data):
        password = validated_data.pop('password')
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user


# Summary: Класс `EmailOrUsernameTokenObtainPairSerializer` описывает сущность и связанную с ней логику.
class EmailOrUsernameTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Allow login by username or email in the `username` field."""
    otp_code = serializers.CharField(required=False, allow_blank=True, write_only=True)
    backup_code = serializers.CharField(required=False, allow_blank=True, write_only=True)

    # Summary: Функция `authenticate` реализует сценарий: authenticate.
    def authenticate(self, attrs):
        return super().authenticate(attrs)

    # Summary: Функция `get_token` реализует сценарий: get token.
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['username'] = user.username
        token['email'] = user.email
        return token

    # Summary: Функция `validate` реализует сценарий: validate.
    def validate(self, attrs):
        # SimpleJWT expects `username` field. We accept email too.
        login = attrs.get('username')
        otp_code = str(attrs.get('otp_code') or '').strip()
        backup_code = str(attrs.get('backup_code') or '').strip()
        if login and '@' in login:
            try:
                user = User.objects.get(email__iexact=login)
                attrs['username'] = user.get_username()
            except User.DoesNotExist:
                pass
        data = super().validate(attrs)

        user = getattr(self, 'user', None)
        if user and getattr(user, 'twofa_enabled', False):
            valid = False
            if otp_code and verify_totp_code(str(getattr(user, 'twofa_secret', '') or ''), otp_code):
                valid = True
            elif backup_code and consume_backup_code(user, backup_code):
                valid = True
            if not valid:
                raise serializers.ValidationError({
                    'detail': '2FA verification failed',
                    'twofa_required': True,
                    'code': 'twofa_required',
                })
        return data
