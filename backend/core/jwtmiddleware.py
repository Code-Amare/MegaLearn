from channels.middleware import BaseMiddleware
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.tokens import UntypedToken
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from django.contrib.auth import get_user_model
from asgiref.sync import sync_to_async
from urllib.parse import parse_qs
import jwt
from django.conf import settings

User = get_user_model()


class JWTAuthMiddleware(BaseMiddleware):
    """
    JWT authentication middleware for WebSockets that
    reads the token from the query string.
    """

    async def __call__(self, scope, receive, send):
        scope["user"] = AnonymousUser()

        # Extract token from query string
        query_string = parse_qs(scope.get("query_string", b"").decode())
        token_list = query_string.get("token")
        token = token_list[0] if token_list else None

        if token:
            try:
                # Validate JWT token
                UntypedToken(token)
                # Decode payload
                payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
                # Fetch user asynchronously
                scope["user"] = await sync_to_async(User.objects.get)(
                    id=payload["user_id"]
                )
            except (InvalidToken, TokenError, User.DoesNotExist, Exception):
                scope["user"] = AnonymousUser()

        return await super().__call__(scope, receive, send)
