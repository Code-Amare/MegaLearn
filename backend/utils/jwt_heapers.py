from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from django.contrib.auth import get_user_model

User = get_user_model()


class JWTAuthenticationFromCookie(JWTAuthentication):
    def authenticate(self, request):
        raw_token = request.COOKIES.get("access_token")
        if raw_token is None:
            return None
        try:
            validated_token = self.get_validated_token(raw_token)
            user = self.get_user(validated_token)
            return user, validated_token
        except (InvalidToken, TokenError):
            return None

    def get_user(self, validated_token):
        """
        Override to skip the `is_active` check.
        """
        try:
            user_id = validated_token["user_id"]
            user = User.objects.get(id=user_id)
            return user  # ignore is_active
        except User.DoesNotExist:
            return None
