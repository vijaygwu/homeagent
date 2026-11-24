"""URL routes: the JSON API under /api and nothing else."""

from django.urls import path

from homeagent.api import api

urlpatterns = [
    path("api/", api.urls),
]
