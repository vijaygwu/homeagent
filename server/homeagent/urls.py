"""URL routes: the JSON API under /api, and the built screens everywhere
else.

The two routes after `api/` are one view's, homeagent/screens.py: one for
`assets` and what is under it, and one for every other path. Neither
matches the path `api` or a path that begins `api/`, so those are answered
as they were before the screens were served here. The routes are always
there: while `settings.SCREENS_DIR` is None the view answers as an unknown
path is answered. A path that holds a line feed may match neither, since
`.` and `$` stop at one, and then gets Django's own 404; the view refuses
one that reaches it.
"""

from django.urls import path, re_path

from homeagent import screens
from homeagent.api import api

urlpatterns = [
    path("api/", api.urls),
    re_path(r"^assets(?:/.*)?$", screens.serve),
    re_path(r"^(?!api(?:/|$)).*$", screens.serve),
]
