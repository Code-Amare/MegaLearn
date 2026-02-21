from channels.generic.websocket import AsyncWebsocketConsumer
from django.contrib.auth.models import AnonymousUser
import json


class PresenceConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope.get("user", AnonymousUser())
        if self.user.is_anonymous:
            await self.close()
            return

        # Groups
        self.group_name = "online_users_group"

        # Add user to global group
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        # --- Track online users in memory or Redis ---
        if not hasattr(self.channel_layer, "online_users"):
            self.channel_layer.online_users = set()
        self.channel_layer.online_users.add(self.user.id)

        # Send initial online users to this user
        initial_online = list(self.channel_layer.online_users)
        await self.send(
            text_data=json.dumps(
                {"type": "initial_online", "online_users": initial_online}
            )
        )

        # Notify everyone else that this user is now online
        await self.channel_layer.group_send(
            self.group_name,
            {"type": "user_status", "user_id": self.user.id, "status": "online"},
        )

    async def disconnect(self, close_code):
        # Remove user from online set
        if hasattr(self.channel_layer, "online_users"):
            self.channel_layer.online_users.discard(self.user.id)

        # Notify others
        await self.channel_layer.group_send(
            self.group_name,
            {"type": "user_status", "user_id": self.user.id, "status": "offline"},
        )

        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    # Receive status messages from the group
    async def user_status(self, event):
        await self.send(
            text_data=json.dumps(
                {"user_id": event["user_id"], "status": event["status"]}
            )
        )


class NotificationConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.channel_layer.group_add("notifications_group", self.channel_name)
        await self.accept()
        await self.send(text_data=json.dumps({"message": "Welcome here bro."}))

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard("notifications_group", self.channel_name)

    async def notification_message(self, event):
        await self.send(text_data=event["data"])  # already JSON
