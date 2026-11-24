"""The one NinjaAPI instance. The schema is exported by a management command
only; nothing serves it or a docs page over HTTP."""

from ninja import NinjaAPI

from accounts.api import router as accounts_router
from tenancy.api import router as tenancy_router

api = NinjaAPI(title="homeagent", version="0.1.0", docs_url=None, openapi_url=None)

api.add_router("", accounts_router)
api.add_router("", tenancy_router)
