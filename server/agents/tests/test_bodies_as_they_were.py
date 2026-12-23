"""The bodies the three earlier agents send are byte for byte what they
were before a request could hold a picture (criterion 2 of
docs/specs/m4-7-2-photograph-reading.md).

Each test builds one request of an agent from values written out here,
hands it to the agent's real model class with a transport in the
provider's place, and holds the bytes the transport was sent to the
length and the SHA-256 they had on `main` at `0e17a63`, before
`agents/model.py` took a user message as blocks. The three digests were
taken there, with this file as it is, and are not worked out again by the
code they hold.

A digest moves when an agent's fixed text, its answer's schema or the SDK
changes, and for nothing else: whoever changes one of those brings the
agent's digest to the change and says so. No request is sent anywhere.
"""

import hashlib
import json
from dataclasses import replace
from typing import Any
from uuid import UUID

from agents.datasheet import Figure
from agents.files import AgentFiles
from agents.invoice import EXPENSE_ACCOUNTS
from agents.model import (
    PROMPTS,
    AnthropicInvoiceModel,
    AssociationEntry,
    EmailText,
    ModelRequest,
    VendorEntry,
)
from agents.questionnaire_model import (
    LENDER_PROMPTS,
    AnthropicQuestionnaireModel,
    DocumentText,
    QuestionnaireRequest,
    SectionText,
)
from agents.report_model import (
    REPORT_PROMPTS,
    AnthropicReportModel,
    ReportRequest,
)
from agents.report_sheet import report_plan
from agents.tests.lender_support import drafted, nothing
from agents.tests.report_support import hand_bill, hand_sheet
from agents.tests.support import CannedTransport, held, message

MODEL = "claude-opus-5-5"

# The length in bytes and the SHA-256 of the one body each agent sends for
# the request written out below, as `main` sent it at `0e17a63`.
INVOICE_BODY = (
    7046,
    "4e9a33a34931b062076eb90852cfa3c7da8962ce0cd549e934985a78ece6a597",
)
# The same request with the third version of the instructions, in use since
# 2026-12-23: one sentence is another (docs/specs/a1-agent-track-record.md).
INVOICE_BODY_V3 = (
    7050,
    "8c8a1dadbf7e0594cad350483cd1e647575378c88cdbf74e792ea7f8f8d25396",
)
LENDER_BODY = (
    9789,
    "22249310b8bfbc256697bab0827e30e1847df1d7b421664235bb880c505e694a",
)
REPORT_BODY = (
    6926,
    "597524c0c62dd8fa9738817e3ac29aad27278afc6940ff0a9848396beaad72b6",
)


def _held_to(body: bytes, stored: tuple[int, str]) -> None:
    assert (len(body), hashlib.sha256(body).hexdigest()) == stored


def _user_content(body: bytes) -> Any:
    return json.loads(body)["messages"][0]["content"]


INVOICE_REQUEST = ModelRequest(
    prompt=PROMPTS["v2"],
    accounts=EXPENSE_ACCOUNTS,
    associations=(
        AssociationEntry(
            id=UUID("01960000-0000-7000-8000-0000000000a1"),
            name="Abbott Townhomes",
            kind="townhome",
            state="TX",
        ),
        AssociationEntry(
            id=UUID("01960000-0000-7000-8000-0000000000a2"),
            name="Baker Condominiums",
            kind="condo",
            state="FL",
        ),
    ),
    vendors=(
        VendorEntry(
            id=UUID("01960000-0000-7000-8000-0000000000c1"),
            name="Greenway Lawn Care",
            trade="landscaping",
            email="gw@example.com",
        ),
        VendorEntry(
            id=UUID("01960000-0000-7000-8000-0000000000c2"),
            name="Zeta Roofing é",
            trade="roofing",
            email=None,
        ),
    ),
    email=EmailText(
        from_address="Greenway <gw@example.com>",
        subject='Invoice 1 "March" <& more>',
        received_date="2025-03-10",
        body="Bill to: Abbott Townhomes\nInvoice number: GW-1\n\\ é中 end",
    ),
    purpose={"email": "01960000-0000-7000-8000-0000000000e1"},
)


def test_the_invoice_agents_body_is_what_it_was(
    files: AgentFiles, marker_key: str
) -> None:
    transport = CannedTransport(message({"outcome": "needs_person", "reason": "x"}))
    model = AnthropicInvoiceModel(MODEL, held(files), transport)
    model.answer(INVOICE_REQUEST)
    (body,) = transport.bodies
    # The user message is one text, and no list of blocks.
    assert isinstance(_user_content(body), str)
    _held_to(body, INVOICE_BODY)


def test_the_third_version_sends_the_same_body_but_for_its_one_sentence(
    files: AgentFiles, marker_key: str
) -> None:
    transport = CannedTransport(message({"outcome": "needs_person", "reason": "x"}))
    model = AnthropicInvoiceModel(MODEL, held(files), transport)
    model.answer(replace(INVOICE_REQUEST, prompt=PROMPTS["v3"]))
    (body,) = transport.bodies
    _held_to(body, INVOICE_BODY_V3)
    corrected = (
        b"You take no action yourself. Your answer may be recorded without a person "
        b"reading it first."
    )
    assert body.count(corrected) == 1
    before = (
        b"You take no action yourself: a person reviews every answer before anything "
        b"is recorded."
    )
    _held_to(body.replace(corrected, before), INVOICE_BODY)


LENDER_REQUEST = QuestionnaireRequest(
    prompt=LENDER_PROMPTS["v6"],
    documents=(
        DocumentText(
            reference="D1",
            id=UUID("01960000-0000-7000-8000-0000000000d1"),
            kind="rules",
            title="Rules",
            effective_date="2001-02-03",
            sections=(
                SectionText("1", "First", "Body one."),
                SectionText("2", "Second", "Body two.", "D2", "An Amendment"),
            ),
        ),
    ),
    figures=(
        Figure("units_total", "Homes in the association", "3", False),
        Figure("units_vacant", "Vacant é", "0", True),
    ),
    lender_name="A Lender",
    unit_label="7",
    questions=("One?", 'Two\nlines & a "quote" <tag> \\ é中?'),
    purpose={"questionnaire": "01960000-0000-7000-8000-0000000000f1"},
)


def test_the_lender_agents_body_is_what_it_was(
    files: AgentFiles, marker_key: str
) -> None:
    transport = CannedTransport(message(drafted(nothing(1), nothing(2)).model_dump()))
    model = AnthropicQuestionnaireModel(MODEL, held(files), transport)
    model.answer(LENDER_REQUEST)
    (body,) = transport.bodies
    assert isinstance(_user_content(body), str)
    _held_to(body, LENDER_BODY)


REPORT_REQUEST = ReportRequest(
    prompt=REPORT_PROMPTS["v1"],
    association_name="Abbott Townhomes",
    month="2025-01",
    items=report_plan(
        hand_sheet(
            accounts={"6100": ("9,000.00", "4,000.00"), "6200": ("100.00", None)},
            bills=(hand_bill("6100", 'INV-1 "é" <x>', "8,000.00"),),
            waiting=hand_bill("6200", "INV-2", "100.00"),
        )
    ),
    purpose={"association": "01960000-0000-7000-8000-0000000000a1", "month": "2025-01"},
)


def test_the_report_agents_body_is_what_it_was(
    files: AgentFiles, marker_key: str
) -> None:
    transport = CannedTransport(message({"statements": []}))
    model = AnthropicReportModel(MODEL, held(files), transport)
    model.write(REPORT_REQUEST)
    (body,) = transport.bodies
    assert isinstance(_user_content(body), str)
    _held_to(body, REPORT_BODY)
