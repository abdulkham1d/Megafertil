from django.urls import path

from calls import views

app_name = "calls"

urlpatterns = [
    path("<int:call_id>/recording/", views.recording, name="recording"),
]
