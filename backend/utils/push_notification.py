from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from django.core.serializers.json import DjangoJSONEncoder
import json
from django.contrib.auth import get_user_model

User = get_user_model()


def send_notification(sender_id, instance, serializer_class):
    channel_layer = get_channel_layer()
    serializer = serializer_class(instance)
    data = json.dumps(serializer.data)

    User = get_user_model()

    users = instance.target_users.all()

    if instance.visibility == "students":
        users |= User.objects.filter(role="student")
    elif instance.visibility == "teachers":
        users |= User.objects.filter(role="teacher")
    elif instance.visibility == "staff":
        users |= User.objects.filter(role="staff")
    elif instance.visibility == "all":
        users |= User.objects.all()

    if instance.target_classes.exists():
        users |= User.objects.filter(
            role="student", student__class_field__in=instance.target_classes.all()
        )

    # exclude sender
    if sender_id:
        users = users.exclude(id=sender_id)

    users = users.distinct()

    for user in users:
        async_to_sync(channel_layer.group_send)(
            f"user_{user.id}_group",
            {"type": "notification_message", "data": data},
        )
