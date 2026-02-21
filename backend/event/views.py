from rest_framework.views import APIView
from rest_framework import status
from rest_framework.response import Response
from .models import Event, EventAttendance
from utils.is_authenticated import is_authenticated_cookie
from utils.jwt_heapers import JWTAuthenticationFromCookie
from utils.permissions import RolePermissionFactory, CsrfExemptMixin
from .serializers import EventSerializer


class EventListCreateAPIView(APIView):
    authentication_classes = [JWTAuthenticationFromCookie]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        events = Event.objects.filter(is_deleted=False)
        # filter by visibility
        events = (
            events.filter(visibility="all")
            | events.filter(target_users=user)
            | events.filter(target_classes__in=user.classes.all())
        )
        serializer = EventSerializer(events.distinct(), many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = EventSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(author=request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# Retrieve, Update, Delete
class EventDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, pk):
        return Event.objects.filter(pk=pk, is_deleted=False).first()

    def get(self, request, pk):
        event = self.get_object(pk)
        serializer = EventSerializer(event)
        return Response(serializer.data)

    def put(self, request, pk):
        event = self.get_object(pk)
        serializer = EventSerializer(event, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, pk):
        event = self.get_object(pk)
        serializer = EventSerializer(event, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        event = self.get_object(pk)
        event.is_deleted = True
        event.save()
        return Response(status=status.HTTP_204_NO_CONTENT)
