from rest_framework_simplejwt.tokens import UntypedToken
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from django.contrib.auth import get_user_model

User = get_user_model()


def is_authenticated_cookie(request):
    raw_token = request.COOKIES.get("access_token")
    if not raw_token:
        return False, None
    try:
        validated_token = UntypedToken(raw_token)  # validates the token
        user_id = validated_token["user_id"]
        user = User.objects.get(id=user_id)
        return True, user
    except (InvalidToken, TokenError, User.DoesNotExist):
        return False, None
