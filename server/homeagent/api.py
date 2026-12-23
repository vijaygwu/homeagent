"""The one NinjaAPI instance. The schema is exported by a management command
only; nothing serves it or a docs page over HTTP."""

from functools import partial

from ninja import NinjaAPI
from ninja.errors import ValidationError

from accounts.api import router as accounts_router
from actions.api import add_command_operations, on_validation_error
from actions.api import router as actions_router
from agents.api import router as agents_router
from agents.close_api import router as close_router
from agents.track import router as track_router
from architectural.api import router as architectural_router
from assistant.api import router as assistant_router
from audit.api import router as audit_router
from correspondence.api import router as correspondence_router
from documents.api import router as documents_router
from inspections.api import router as inspections_router
from ledger.api import router as ledger_router
from ledger.statements_api import router as statements_router
from ledger.vendors_api import router as vendors_router
from onboarding.api import router as onboarding_router
from onboarding.sheet_api import router as rule_sheet_router
from packets.api import router as packets_router
from portal.api import router as portal_router
from reserves.api import router as reserves_router
from tenancy.api import router as tenancy_router
from vendorportal.api import router as vendor_portal_router
from vendors.api import router as liability_router
from work.api import router as work_router

api = NinjaAPI(title="homeagent", version="0.1.0", docs_url=None, openapi_url=None)

api.add_router("", accounts_router)
api.add_router("", tenancy_router)
api.add_router("", actions_router)
api.add_router("", audit_router)
api.add_router("", ledger_router)
api.add_router("", statements_router)
api.add_router("", vendors_router)
api.add_router("", liability_router)
api.add_router("", agents_router)
api.add_router("", close_router)
api.add_router("", track_router)
api.add_router("", portal_router)
api.add_router("", vendor_portal_router)
api.add_router("", packets_router)
api.add_router("", documents_router)
api.add_router("", inspections_router)
api.add_router("", correspondence_router)
api.add_router("", assistant_router)
api.add_router("", architectural_router)
api.add_router("", onboarding_router)
api.add_router("", rule_sheet_router)
api.add_router("", reserves_router)
api.add_router("", work_router)
# One POST /commands/<name> per registered command.
add_command_operations(api.default_router)
# A command request with a bad body is audited before it is answered.
api.add_exception_handler(ValidationError, partial(on_validation_error, api))
