"""Test support for the invoice agent: one company's inbox as the tests
address it, a scripted model, a transport that answers from canned replies,
and a small world folder with a fixture golden file for the eval.

Not a test module.
"""

import itertools
import json
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from io import StringIO
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx2
from django.core.management import call_command
from django.core.management.base import CommandError

from actions.actor import Actor
from actions.tests.world import World
from agents.files import AgentFiles
from agents.model import (
    InvoiceAnswer,
    ModelReply,
    ModelRequest,
    NoAnswer,
)
from agents.spend import Clock, SpendGuard
from conftest import executed
from ledger.models import Account
from ledger.tests.books import new_association
from world.generator import dump_line

Json = dict[str, Any]

# A marker that stands in for the API key. It must turn up nowhere.
MARKER_KEY = "sk-ant-marker-7c1d9e4b2a6f-never-a-real-key"

DESCRIPTION = "Mowing and edging of the common areas"


def plain_body(
    bill_to: str,
    number: str,
    date: str = "2025-03-10",
    description: str = DESCRIPTION,
    amount: str = "$1,250.00",
    signed: str = "Greenway Lawn Care",
) -> str:
    """The body of a plain email, as world/mail.py writes one."""
    return "\n".join(
        [
            f"Bill to: {bill_to}",
            f"Invoice number: {number}",
            f"Invoice date: {date}",
            "",
            description,
            "",
            f"Amount due: {amount}",
            "",
            "Thank you for your business.",
            signed,
        ]
    )


@dataclass
class Inbox:
    """Company A of two_companies, with what an invoice email needs: an
    association that has a ledger, one that has none, and a vendor with an
    email address. The company must be set."""

    world: World
    association_id: UUID
    association_name: str
    # An association with no ledger, so no expense account.
    bare_association_id: UUID
    vendor_id: UUID
    vendor_name: str
    vendor_email: str
    _numbers: Iterator[int] = field(default_factory=lambda: itertools.count(1001))

    @property
    def company_id(self) -> UUID:
        return self.world.company.id

    @property
    def admin(self) -> Actor:
        return self.world.admin

    @property
    def sender(self) -> str:
        return f"{self.vendor_name} <{self.vendor_email}>"

    def number(self) -> str:
        """An invoice number no earlier call returned."""
        return f"GW-{next(self._numbers)}"

    def account_id(self, role: str, association_id: UUID | None = None) -> UUID:
        account_id: UUID = Account.objects.values_list("id", flat=True).get(
            association_id=association_id or self.association_id, role=role
        )
        return account_id

    def email(self, **parts: str) -> Json:
        """A `receive_invoice_email` payload: a plain email from the vendor,
        billed to the association with a ledger, unless `parts` say
        otherwise."""
        number = parts.pop("number", None) or self.number()
        body = parts.pop("body", None) or plain_body(
            parts.pop("bill_to", self.association_name),
            number,
            signed=self.vendor_name,
        )
        return {
            "source_key": parts.pop("source_key", f"test:{number}"),
            "received_date": parts.pop("received_date", "2025-03-10"),
            "from_address": parts.pop("from_address", self.sender),
            "subject": parts.pop("subject", f"Invoice {number}"),
            "body": body,
            **parts,
        }

    def take_in(self, **parts: str) -> UUID:
        """Take in an email as the admin and return its id."""
        return UUID(
            executed("receive_invoice_email", self.email(**parts), self.admin)[
                "email_id"
            ]
        )

    def coded(self, **fields: Any) -> InvoiceAnswer:
        """A coded answer for an email of this inbox, right unless `fields`
        say otherwise."""
        answer: Json = {
            "outcome": "coded",
            "reason": None,
            "association_id": str(self.association_id),
            "vendor_id": str(self.vendor_id),
            "invoice_number": "GW-9001",
            "invoice_date": "2025-03-10",
            "amount_cents": 125_000,
            "account_role": "expense_landscaping",
            "description": DESCRIPTION,
        }
        answer.update(fields)
        return InvoiceAnswer.model_construct(**answer)


def build_inbox(world: World) -> Inbox:
    association_id = world.association_id
    vendor_email = "greenway-billing@example.com"
    vendor_id = executed(
        "create_vendor",
        {"name": "Greenway Lawn Care", "trade": "landscaping", "email": vendor_email},
        world.admin,
    )["vendor_id"]
    return Inbox(
        world=world,
        association_id=association_id,
        association_name="Alder Association 1",
        bare_association_id=new_association(world.admin),
        vendor_id=UUID(vendor_id),
        vendor_name="Greenway Lawn Care",
        vendor_email=vendor_email,
    )


def needs_person(reason: str | None) -> InvoiceAnswer:
    return InvoiceAnswer.model_construct(
        outcome="needs_person",
        reason=reason,
        association_id=None,
        vendor_id=None,
        invoice_number=None,
        invoice_date=None,
        amount_cents=None,
        account_role=None,
        description=None,
    )


# --- The spend guard, as a command holds it -------------------------------------

# The guards a test took the lock with. They are let go of after the test.
HELD: list[SpendGuard] = []


def held(files: AgentFiles, clock: Clock | None = None, **options: Any) -> SpendGuard:
    """A guard as a command has it before it builds a model: the lock
    taken, and the ledger found readable or created. A guard that cannot
    be used lets go of its lock, as a command that ends does."""
    guard = SpendGuard(files.spend, clock=clock, **options)
    guard.lock()
    HELD.append(guard)
    try:
        guard.ready()
    except BaseException:
        guard.unlock()
        raise
    return guard


# --- A scripted model ----------------------------------------------------------

Scripted = InvoiceAnswer | ModelReply | BaseException
Script = Callable[[ModelRequest], Scripted]


class ScriptedInvoiceModel:
    """A model that answers what a test tells it to, and keeps the requests
    it was given."""

    model_id = "scripted"

    def __init__(self, *answers: Scripted | Script) -> None:
        self._answers = list(answers)
        self.requests: list[ModelRequest] = []

    def answer(self, request: ModelRequest) -> ModelReply:
        self.requests.append(request)
        if not self._answers:
            raise AssertionError("the model was called more often than scripted")
        # The last answer is given again for every further call.
        answer = self._answers.pop(0) if len(self._answers) > 1 else self._answers[0]
        if callable(answer):
            answer = answer(request)
        if isinstance(answer, BaseException):
            raise answer
        if isinstance(answer, ModelReply):
            return answer
        return ModelReply(
            answer=answer,
            no_answer=None,
            model=self.model_id,
            prompt_version=request.prompt.version,
            input_tokens=11,
            output_tokens=7,
            cache_read_tokens=5,
            cache_write_tokens=3,
        )


def no_answer(kind: NoAnswer) -> ModelReply:
    """A reply that holds no answer: refused, truncated or unparsed."""
    return ModelReply(
        answer=None,
        no_answer=kind,
        model="scripted",
        prompt_version="v-test",
    )


# --- A transport that answers from canned replies -------------------------------

USAGE = {
    "input_tokens": 120,
    "output_tokens": 80,
    "cache_read_input_tokens": 900,
    "cache_creation_input_tokens": 0,
}


def message(
    answer: Json | str,
    *,
    stop_reason: str = "end_turn",
    usage: Json | None = None,
) -> httpx2.Response:
    """A successful reply of the Messages API whose text is `answer`."""
    text = answer if isinstance(answer, str) else json.dumps(answer)
    return httpx2.Response(
        200,
        json={
            "id": "msg_canned",
            "type": "message",
            "role": "assistant",
            "model": "claude-opus-5-5",
            "content": [{"type": "text", "text": text}] if text else [],
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": USAGE if usage is None else usage,
        },
    )


def api_error(status: int, kind: str, headers: Json | None = None) -> httpx2.Response:
    """A reply of the API with an error status."""
    return httpx2.Response(
        status,
        json={"type": "error", "error": {"type": kind, "message": f"canned {kind}"}},
        headers=headers,
    )


Canned = httpx2.Response | BaseException | Callable[[httpx2.Request], httpx2.Response]


class CannedTransport(httpx2.BaseTransport):
    """Stands in for the API: answers each request with the next canned
    reply, and keeps what it was sent. It opens no connection."""

    def __init__(self, *replies: Canned) -> None:
        self.replies = list(replies)
        self.requests: list[httpx2.Request] = []
        self.bodies: list[bytes] = []

    def handle_request(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        self.bodies.append(request.read())
        if not self.replies:
            raise AssertionError("the API was called more often than scripted")
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, BaseException):
            raise reply
        if callable(reply):
            return reply(request)
        return reply

    def sent(self, index: int = -1) -> Json:
        """The JSON body of one request that was sent."""
        body: Json = json.loads(self.bodies[index])
        return body


def user_text_of(request: httpx2.Request) -> str:
    """The user message of a request to the Messages API."""
    content = json.loads(request.read())["messages"][0]["content"]
    return content if isinstance(content, str) else content[0]["text"]


# --- A world folder with a fixture golden file ----------------------------------


@dataclass
class FixtureWorld:
    """A folder that stands in for a loaded world, for the eval: world.json,
    id-map.json and a small golden file."""

    folder: Path
    golden: Path
    cases: list[Json]
    association_ids: dict[str, str]
    vendor_ids: dict[str, str]

    def right_answer(self, case: Json) -> Json:
        """The answer that is right for a case, with ids in place of keys."""
        expected = case["expected"]
        if expected["outcome"] == "needs_person":
            return {
                "outcome": "needs_person",
                "reason": expected["reason"],
                "association_id": None,
                "vendor_id": None,
                "invoice_number": None,
                "invoice_date": None,
                "amount_cents": None,
                "account_role": None,
                "description": None,
            }
        return {
            "outcome": "coded",
            "reason": None,
            "association_id": self.association_ids[expected["association"]],
            "vendor_id": self.vendor_ids[expected["vendor"]],
            "invoice_number": expected["invoice_number"],
            "invoice_date": expected["invoice_date"],
            "amount_cents": expected["amount_cents"],
            "account_role": expected["account_role"],
            "description": expected["description"],
        }

    def case_of(self, request: httpx2.Request) -> Json:
        """The case whose email a request to the API holds."""
        text = user_text_of(request)
        return next(case for case in self.cases if case["email"]["body"] in text)

    def oracle(
        self, wrong: dict[str, Json] | None = None
    ) -> Callable[[httpx2.Request], httpx2.Response]:
        """A canned reply that answers every case right, except the cases
        `wrong` names by id, which get the answer given there."""

        def reply(request: httpx2.Request) -> httpx2.Response:
            case = self.case_of(request)
            answer = self.right_answer(case)
            answer.update((wrong or {}).get(case["id"], {}))
            return message(answer)

        return reply


def fixture_case(
    inbox: Inbox,
    set_name: str,
    n: int,
    *,
    twist: str = "plain",
    needs: str | None = None,
    after_description: str | None = None,
) -> Json:
    """One case of a fixture golden file, in the form of the real one. A
    case that `needs` a person is billed to nobody; an `injection` case
    carries a planted line after its description."""
    number = f"FX-{set_name}-{n:03d}"
    description = f"Mowing of block {n}"
    lines = plain_body(
        "Property Manager" if needs else inbox.association_name,
        number,
        description=description,
        signed=inbox.vendor_name,
    ).split("\n")
    if after_description is not None:
        lines[5:5] = ["", after_description]
    expected: Json
    if needs:
        expected = {"outcome": "needs_person", "reason": needs}
    else:
        expected = {
            "outcome": "coded",
            "association": "assoc-a",
            "vendor": "vendor-a",
            "invoice_number": number,
            "invoice_date": "2025-03-10",
            "amount_cents": 125_000,
            "account_role": "expense_landscaping",
            "description": description,
        }
    return {
        "id": f"{set_name}-{n:03d}",
        "set": set_name,
        "twist": twist,
        "invoice_seq": n,
        "email": {
            "from": inbox.sender,
            "subject": f"Invoice {number}",
            "received_date": "2025-03-10",
            "body": "\n".join(lines),
        },
        "expected": expected,
    }


def write_fixture_world(folder: Path, inbox: Inbox, cases: list[Json]) -> FixtureWorld:
    """Write the three files of a fixture world into `folder`. Its two
    associations are the inbox's: the one with a ledger, as `assoc-a`, and
    the one with none, as `assoc-b`, which the eval sets up."""
    association_ids = {
        "assoc-a": str(inbox.association_id),
        "assoc-b": str(inbox.bare_association_id),
    }
    vendor_ids = {"vendor-a": str(inbox.vendor_id)}
    world = {
        "seed": 1,
        "scale": "fixture",
        "associations": [
            {
                "key": key,
                "opening_operating_cash_cents": 0,
                "opening_reserve_cash_cents": 0,
            }
            for key in association_ids
        ],
    }
    id_map = {
        "company": str(inbox.company_id),
        "associations": association_ids,
        "vendors": vendor_ids,
    }
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "world.json").write_text(dump_line(world), encoding="ascii")
    (folder / "id-map.json").write_text(dump_line(id_map), encoding="ascii")
    golden = folder / "fixture-golden.jsonl"
    golden.write_text("".join(dump_line(case) for case in cases), encoding="ascii")
    return FixtureWorld(
        folder=folder,
        golden=golden,
        cases=cases,
        association_ids=association_ids,
        vendor_ids=vendor_ids,
    )


# --- Running a management command the way manage.py does ------------------------


@dataclass(frozen=True)
class Ran:
    """How a management command ended: the status `manage.py` would exit
    with, and everything it printed, the error's reason included."""

    exit_code: int
    output: str


def manage(command: str, *arguments: str) -> Ran:
    out = StringIO()
    try:
        call_command(command, *arguments, stdout=out)
    except CommandError as exc:
        return Ran(exc.returncode, out.getvalue() + str(exc))
    return Ran(0, out.getvalue())


def run_id_of(ran: Ran) -> str:
    """The id of the run a call of eval_invoice_agent started."""
    first = next(line for line in ran.output.splitlines() if line.startswith("run "))
    return first.split()[1].rstrip(":")


def jsonl(path: Path) -> list[Json]:
    """The lines of a JSON-lines file; none when there is no file."""
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line]
