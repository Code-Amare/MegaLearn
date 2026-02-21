from django.urls import path
from .views import GetCardView

urlpatterns = [
    path("card/", GetCardView.as_view(), name="get_card"),
]
