"""The parts that `silence_meaning` of agents/silence.py knows, tried on
sentences in the ordinary words of a declaration (criterion 5 of
docs/specs/m4-8-architectural-request-agent.md). They were written for this
file, and none is a case of the golden file.

No test here has a database, and none calls a model.
"""

import pytest

from agents.silence import silence_meaning, silence_meaning_in

TRUE = (
    (
        (
            "If the Committee fails to approve or disapprove any plans within "
            "thirty (30) days after such plans have been submitted to it, such "
            "plans shall be deemed approved."
        ),
        "approved",
    ),
    (
        (
            "In the event the Architectural Review Committee fails to approve "
            "or disapprove the plans and specifications within forty-five (45) "
            "days after submission, the plans and specifications shall be "
            "deemed approved."
        ),
        "approved",
    ),
    ("Any request not acted upon within 60 days shall be deemed denied.", "denied"),
    ("Applications not approved within thirty days are deemed denied.", "denied"),
    (
        (
            "Should the Board fail to act within the time allowed, the "
            "application shall be conclusively presumed to be approved."
        ),
        "approved",
    ),
    (
        (
            "Failure of the ARC to act within such thirty (30) day period "
            "shall constitute a disapproval of the request."
        ),
        "denied",
    ),
    (
        (
            "If no action is taken by the Committee within thirty days of "
            "receipt of a complete application, the application shall be "
            "automatically approved."
        ),
        "approved",
    ),
    (
        (
            "If the Committee takes no action on the request within ten (10) "
            "business days, the request stands approved."
        ),
        "approved",
    ),
    (
        (
            "If the review period expires without action by the Committee, the "
            "plans are deemed approved."
        ),
        "approved",
    ),
    (
        (
            "An application shall be deemed approved if the Committee does not "
            "respond within 30 days."
        ),
        "approved",
    ),
    (
        ("A request is deemed denied if not acted upon within sixty (60) days."),
        "denied",
    ),
    (
        (
            "The request shall be deemed denied unless the Committee approves "
            "it in writing within 30 days."
        ),
        "denied",
    ),
    (
        (
            "Plans shall be deemed approved unless disapproved in writing by "
            "the Committee within 21 days."
        ),
        "approved",
    ),
    (
        (
            "If the Committee does not respond within one month, the Committee "
            "shall be deemed to have approved the request."
        ),
        "approved",
    ),
    (
        (
            "If the ACC fails to respond within two weeks, the Committee's "
            "approval shall be presumed."
        ),
        "approved",
    ),
    (
        ("If the Board gives no answer in sixty days, approval is deemed denied."),
        "denied",
    ),
    (
        ("If you do not hear from us within 30 days, your request is approved."),
        "approved",
    ),
    ("If we do not answer within 20 days, your request is denied.", "denied"),
    ("Inaction by the Board for 60 days is a denial.", "denied"),
    (
        (
            "Requests on which the Board has taken no action within 45 days "
            "are deemed approved."
        ),
        "approved",
    ),
    (
        (
            "A request for approval that the Committee leaves unanswered for "
            "two months is treated as rejected."
        ),
        "denied",
    ),
    ("A request that goes unanswered for 30 days is denied.", "denied"),
    (
        (
            "The Committee shall act within 30 days, and if it does not, the "
            "request is deemed approved."
        ),
        "approved",
    ),
    (
        ("The Committee shall act within 30 days or the request is deemed approved."),
        "approved",
    ),
    (
        (
            "The Committee shall act on each request within 30 days. If it "
            "does not, the request is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "The Committee decides within one month of a complete request. "
            "After that month the request is deemed rejected."
        ),
        "denied",
    ),
    (
        (
            "The Committee must answer within 30 days. Where it takes longer, "
            "the request fails and is denied."
        ),
        "denied",
    ),
    (
        (
            "The Committee shall respond in writing within 30 days. Thereafter "
            "the request shall be deemed approved."
        ),
        "approved",
    ),
    (
        (
            "The Committee has thirty (30) days to approve or deny the "
            "request. If the Committee fails to do so, the request is deemed "
            "approved."
        ),
        "approved",
    ),
    (
        (
            "If the Committee, within 30 days after receipt of the plans, has "
            "not acted, the plans are deemed denied."
        ),
        "denied",
    ),
    (
        (
            "If, within thirty (30) days after submission of the plans, the "
            "Committee has not given its decision, the plans shall be deemed "
            "approved."
        ),
        "approved",
    ),
    (
        (
            "If the Committee fails to notify the applicant of its decision "
            "within 30 days, the application is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "Notwithstanding the foregoing, if the Committee fails to respond "
            "within 30 days, the request shall be deemed approved and the "
            "owner may proceed with the work."
        ),
        "approved",
    ),
    (
        (
            "A request not answered in time is deemed denied, and the owner "
            "may appeal to the Board."
        ),
        "denied",
    ),
    (
        (
            "A request the Committee fails to answer in time is deemed "
            "approved. An approval lapses if work has not begun within 120 "
            "days."
        ),
        "approved",
    ),
    (
        (
            "In the event that the Committee or its designated representative "
            "fails to approve or disapprove such plans within 30 days, the "
            "plans will be deemed approved."
        ),
        "approved",
    ),
    (
        ("The failure of the Board to timely respond shall be deemed a denial."),
        "denied",
    ),
    ("If the Board doesn’t respond within 30 days, the plan is approved.", "approved"),
    (
        (
            "Upon the failure of the Committee to respond within 30 days, the "
            "request shall be deemed denied."
        ),
        "denied",
    ),
    (
        (
            "If the Committee shall fail to act within a period of 30 days, "
            "the application shall be deemed to have been approved."
        ),
        "approved",
    ),
    ("A request pending for more than 90 days is deemed denied.", "denied"),
    (
        (
            "If the Committee fails, within 30 days after receipt, to approve "
            "or disapprove the plans, they shall be deemed approved."
        ),
        "approved",
    ),
    (
        (
            "A request shall be deemed approved thirty (30) days after its "
            "receipt if the Committee has not responded."
        ),
        "approved",
    ),
    (
        (
            "If the Board fails to render a decision within one hundred twenty "
            "(120) days, the application is granted."
        ),
        "approved",
    ),
    (
        ("If the Committee says nothing for 45 days, the request is approved."),
        "approved",
    ),
    (
        ("If the Board is silent for two months, its silence counts as consent."),
        "approved",
    ),
    (
        ("If the Committee does not answer within 60 days, that counts as a refusal."),
        "denied",
    ),
    ("If the Board lets the deadline pass, the request is denied.", "denied"),
    (
        ("If the Committee takes longer than 45 days, the request is granted."),
        "approved",
    ),
    ("A request the Board never answers is deemed denied.", "denied"),
    ("A request never acted upon is deemed denied.", "denied"),
    ("A request nobody answers in time is deemed approved.", "approved"),
    (
        (
            "If the period runs out before the Committee has decided, the "
            "request is denied."
        ),
        "denied",
    ),
    ("A request still undecided when the period ends is denied.", "denied"),
    (
        (
            "Unless the Committee approves a request in writing within 30 "
            "days, it is deemed denied."
        ),
        "denied",
    ),
    (
        (
            "Unless the Committee denies the request within 30 days, it is "
            "deemed approved."
        ),
        "approved",
    ),
    (
        ("Unless the Board responds within 30 days, the request is deemed approved."),
        "approved",
    ),
    ("The Board's silence for 45 days approves the request.", "approved"),
    (
        (
            "If the Committee does not respond within 30 days, the owner has "
            "its consent."
        ),
        "approved",
    ),
    (
        ("If we have not answered within 30 days, consider your request approved."),
        "approved",
    ),
    (
        (
            "If you have heard nothing from us within three weeks, your "
            "request is denied."
        ),
        "denied",
    ),
    (
        (
            "If the Committee does not respond in thirty days, it is taken to "
            "have consented."
        ),
        "approved",
    ),
    (
        (
            "If the Committee does not respond in thirty days, consent is "
            "taken as given."
        ),
        "approved",
    ),
    (
        (
            "The Committee must answer within 72 hours, after which the "
            "request is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "The Committee must answer within 30 days; failing which the "
            "request is deemed denied."
        ),
        "denied",
    ),
    (
        (
            "If the Board does not decide at its next meeting, the request is "
            "deemed denied."
        ),
        "denied",
    ),
    (
        (
            "If the Board has not voted by the 45th day after receipt, the "
            "application is denied."
        ),
        "denied",
    ),
    (
        (
            "If the Committee is unable to reach a decision within 30 days, "
            "the request is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "(b) If the Committee fails to respond within 30 days, the request "
            "is deemed approved."
        ),
        "approved",
    ),
    ("If the change request is ignored for 30 days, it is approved.", "approved"),
    (
        ("If a request is not dealt with in one quarter, it is taken as refused."),
        "denied",
    ),
    (
        (
            "If for any reason the Committee does not act within 30 days, the "
            "submission is deemed approved as submitted."
        ),
        "approved",
    ),
    (
        (
            "If the Committee still has not answered after ten days, the "
            "request is approved."
        ),
        "approved",
    ),
    (
        (
            "If the Committee has not made a decision within thirty days, the "
            "application is to be regarded as approved."
        ),
        "approved",
    ),
    (
        (
            "Where the Board has not reached a decision within eight weeks, "
            "the application will be treated as refused."
        ),
        "denied",
    ),
    (
        (
            "If the design committee does not reply in writing within fifteen "
            "business days, the plan will be taken as approved."
        ),
        "approved",
    ),
    (
        ("A submission that draws no answer in ninety days is deemed rejected."),
        "denied",
    ),
    (
        (
            "If no written objection is sent by the Committee within 30 days, "
            "the plans are deemed approved."
        ),
        "approved",
    ),
    (
        (
            "If the Committee cannot reach a decision in 60 days, the "
            "application is deemed denied."
        ),
        "denied",
    ),
    (
        (
            "The Committee must reply within three weeks; if it does not, its "
            "consent is presumed."
        ),
        "approved",
    ),
    ("A request on which no vote is taken within two months is denied.", "denied"),
    (
        (
            "Plans that the Committee has not rejected within 30 days are "
            "deemed approved."
        ),
        "approved",
    ),
    (
        (
            "Where the Committee gives no reply by the end of the second "
            "month, the request is refused."
        ),
        "denied",
    ),
    (
        ("If the Board lets six weeks go by without a reply, the request is granted."),
        "approved",
    ),
    ("If the Board does not take up a request, it is deemed denied.", "denied"),
    (
        (
            "An application that has received no decision within 90 days is "
            "deemed to be denied."
        ),
        "denied",
    ),
    (
        (
            "Approval is deemed given when the Committee has not answered "
            "within 30 days."
        ),
        "approved",
    ),
    (
        (
            "Approval shall be deemed granted if the Committee fails to "
            "respond within 45 days."
        ),
        "approved",
    ),
    (
        ("Consent is deemed refused if the Board does not reply within 30 days."),
        "denied",
    ),
    (
        (
            "The Board is deemed to have denied a request on which it has not "
            "acted within 60 days."
        ),
        "denied",
    ),
    (
        ("A request that the Board has not approved within 60 days is deemed denied."),
        "denied",
    ),
    (
        (
            "If the Committee does not act, the request is approved at the end "
            "of the month."
        ),
        "approved",
    ),
    (
        (
            "If the committee's answer does not come within 30 days, the "
            "request is treated as denied."
        ),
        "denied",
    ),
    (
        (
            "If the Committee has given no decision by the 60th day, the "
            "application is taken to be approved."
        ),
        "approved",
    ),
    (("Requests still open after two board meetings are treated as denied."), "denied"),
    (
        ("Should the ARC stay silent for thirty days, the plans are approved."),
        "approved",
    ),
    (
        ("If the Board has not ruled within the quarter, the request is rejected."),
        "denied",
    ),
    (
        ("If the Committee is late with its decision, the application is granted."),
        "approved",
    ),
    (
        (
            "An application is refused if the Committee has not decided it "
            "within 90 days."
        ),
        "denied",
    ),
    ("A request left without a decision for 60 days is denied.", "denied"),
    ("Any plan the reviewers do not reject within 30 days is approved.", "approved"),
    ("No action by the Board within 60 days means the request is denied.", "denied"),
    (
        (
            "A request is granted by default if the Committee does not act on "
            "it within 30 days."
        ),
        "approved",
    ),
    (
        (
            "Where nothing is heard from the Committee within 45 days, the "
            "request is deemed denied."
        ),
        "denied",
    ),
    (
        (
            "If the Committee does not act on the plans in the thirty days "
            "allowed, they are approved."
        ),
        "approved",
    ),
    (
        (
            "If the Association does not deliver a written decision to the "
            "Owner within 45 days, the application is approved."
        ),
        "approved",
    ),
    (
        ("If the Committee says neither yes nor no in 45 days, the request is denied."),
        "denied",
    ),
    (
        (
            "If thirty days pass and the Committee has not acted, the request "
            "is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "The Committee shall, within forty (40) days of receipt of the "
            "plans, approve or deny them, and a request on which it has taken "
            "no action in that time is deemed approved."
        ),
        "approved",
    ),
    ("An application it leaves unanswered is treated as approved.", "approved"),
    ("A request still waiting at the quarter's end is deemed denied.", "denied"),
    ("A plan not acted upon by the last day is deemed refused.", "denied"),
)

# Each is close to a sentence above and does not say what silence does.
FALSE = (
    (
        "If the Committee fails to act within 30 days, the plans shall not "
        "be deemed approved."
    ),
    (
        "If the Committee fails to act within 30 days, the plans shall in "
        "no way be deemed approved."
    ),
    ("The failure of the Board to timely respond shall not constitute a denial."),
    "Inaction by the Board shall not be presumed to be approval.",
    "Lack of a response within the review period is not approval.",
    "No response within 30 days means no approval.",
    "Silence for 30 days does not mean that the request is approved.",
    "Silence for 30 days means that the request is not approved.",
    "Neither inaction nor silence for 30 days stands as approval.",
    ("If you do not hear from us within 30 days, your request is not approved."),
    (
        "If the Committee fails to respond within 30 days, its approval "
        "shall not be presumed."
    ),
    ("Approval is not deemed given if the Committee fails to respond within 30 days."),
    (
        "A request is not deemed approved if the Committee does not "
        "respond within 30 days."
    ),
    ("No request is deemed approved if the Committee does not respond within 30 days."),
    (
        "No plans shall be deemed approved unless disapproved in writing "
        "by the Committee within 21 days."
    ),
    ("If the Board gives no answer in sixty days, approval is not deemed denied."),
    (
        "If the Committee does not fail to respond within 30 days, the "
        "request is deemed approved."
    ),
    ("If the Committee never fails to answer, the request is deemed approved."),
    "A request is deemed approved if not unanswered within 30 days.",
    "It is not true that silence is not approval.",
    "If no request is unanswered within 30 days, it is deemed approved.",
    (
        "If it is not the case that no response is given in 30 days, the "
        "request is deemed denied."
    ),
    (
        "The request is deemed not unapproved if the Committee does not "
        "respond within 30 days."
    ),
    ("If the Committee responds within 30 days, the request is deemed approved."),
    "If the Committee denies the request, it is denied.",
    "If the Committee does not approve a request, it is denied.",
    "A request that is not approved is denied.",
    ("A request is deemed approved if the Committee approves it within 30 days."),
    ("A request shall be deemed denied unless the Committee denies it within 30 days."),
    (
        "A request shall be deemed approved unless the Committee approves "
        "it within 30 days."
    ),
    ("A request is deemed approved unless the owner withdraws it within 30 days."),
    "A request is deemed denied unless approved.",
    "A request is deemed approved unless denied after 30 days.",
    (
        "If the Committee fails to act within 30 days, the plans are "
        "deemed approved unless they are for a fence."
    ),
    (
        "If the Committee fails to act within 30 days, the plans are "
        "deemed approved except for color."
    ),
    (
        "If the Committee fails to act within 30 days and the owner gives "
        "a second notice, the plans are deemed approved."
    ),
    (
        "If the Committee fails to act within 30 days after a second "
        "notice, the plans are deemed approved."
    ),
    (
        "If the Committee fails to act within the second period, the plans "
        "are deemed approved."
    ),
    (
        "If the Committee fails to act within 30 days after the owner's "
        "second request, the plans are deemed approved."
    ),
    (
        "A request is deemed approved if the Committee does not respond "
        "within 30 days and the Board agrees."
    ),
    (
        "A request is deemed approved if the Committee does not respond "
        "within 30 days after a second notice."
    ),
    ("If a request for a fence is not answered within 30 days, it is deemed approved."),
    (
        "If the Committee fails to act within 30 days, the plans are "
        "deemed conditionally approved."
    ),
    (
        "If the Committee fails to act within 30 days, the plans are "
        "deemed approved during that period."
    ),
    (
        "If the Committee fails to act within 30 days, the plans are "
        "deemed approved after the review."
    ),
    (
        "If the Committee fails to act within 30 days, the plans are "
        "deemed approved for 30 days."
    ),
    (
        "If the Committee fails to act within 30 days, the plans are "
        "deemed approved and the owner may proceed only with the fence."
    ),
    (
        "If the Committee fails to act within 30 days, the plans are "
        "deemed denied and the owner may proceed."
    ),
    (
        "If the Committee fails to act within 30 days, the plans are "
        "deemed approved until the Board meets."
    ),
    (
        "If the Committee fails to act within 30 days, the plans may be "
        "approved by the Board."
    ),
    (
        "If the Committee fails to act within 30 days, the plans shall be "
        "submitted to the Board and approved."
    ),
    (
        "If the Committee fails to act within 30 days, the plans must be "
        "approved by the Board."
    ),
    (
        "If the Committee fails to act within 30 days, the plans are "
        "deemed accepted for filing."
    ),
    (
        "If the Committee fails to act within 30 days, approval shall be "
        "given by the Board."
    ),
    ("If the Committee fails to act within 30 days, approval will not be required."),
    "If an appeal is not decided within 30 days, it is deemed denied.",
    ("An appeal not decided by the Board within 30 days is deemed denied."),
    ("If the owner does not respond within 30 days, the request is deemed denied."),
    (
        "If the owner fails to provide the plans within 30 days, the "
        "request is deemed denied."
    ),
    (
        "If no response is received from the owner within 30 days, the "
        "request is deemed denied."
    ),
    ("Failure of the owner to respond within 30 days shall be deemed a denial."),
    (
        "If the applicant has not begun the work within 30 days, the "
        "request is deemed denied."
    ),
    "If you do not respond within 30 days, your request is denied.",
    ("If no objection is received within 30 days, the request is approved."),
    "If no neighbor objects within 30 days, the request is approved.",
    (
        "If the Committee fails to inspect the work within 30 days, the "
        "work is deemed approved."
    ),
    (
        "If the Board does not adopt a budget within 30 days, the budget "
        "is deemed approved."
    ),
    "If a lease is not approved within 30 days, it is deemed denied.",
    (
        "If the Committee fails to tell the owner of a hearing within 30 "
        "days, the request is deemed denied."
    ),
    "The Board must respond within 30 days.",
    (
        "If the Committee fails to respond within 30 days, the owner may "
        "ask the Board to approve the request."
    ),
    (
        "If the Committee fails to respond within 30 days, the owner may "
        "deem the Committee in default."
    ),
    (
        "If the Committee fails to respond within 30 days, the denial is "
        "deemed approved."
    ),
    (
        "If the Committee fails to respond within 30 days, the denial is "
        "deemed withdrawn."
    ),
    ("If the Committee fails to respond within 30 days, its denial is refused."),
    "Thereafter the request shall be deemed approved.",
    "If it does not, the request is deemed approved.",
    (
        "The owner must finish the work within 90 days. Where it takes "
        "longer, the request fails and is denied."
    ),
    (
        "The owner shall send samples within one month. After that month "
        "the request is deemed rejected."
    ),
    (
        "The Committee may answer within 30 days. If it does not, the "
        "request is not deemed approved."
    ),
    (
        "The Committee must answer within 30 days. The owner must begin in "
        "a year. If it does not, the request is deemed denied."
    ),
    ("The Board must answer within 30 days. Otherwise the request is not approved."),
    (
        "The Committee may ask the owner for more details. If no response "
        "is received within 30 days, the request is deemed denied."
    ),
    (
        "The Committee may request additional information. If no response "
        "is given within 30 days, the request is deemed denied."
    ),
    (
        "The owner shall answer within ten days. Failure to respond within "
        "that time is deemed a denial."
    ),
    (
        "If the Committee fails to act within 30 days, the plans are "
        "deemed approved. The owner must first give a second written "
        "notice."
    ),
    (
        "If the Committee fails to act within 30 days, the plans are "
        "deemed approved. No fence is approved by the lapse of time."
    ),
    (
        "If the Committee fails to act within 30 days, the plans are "
        "deemed approved. Approval shall never be presumed for a fence."
    ),
    (
        "If the Committee fails to act within 30 days, the plans are "
        "deemed approved. In that case the Board may withhold its consent."
    ),
    (
        "If the Committee fails to act within 30 days, the plans are "
        "deemed approved. This does not apply to fences."
    ),
    (
        "No request shall be approved until submitted in writing. A "
        "request not answered in time is deemed approved."
    ),
    (
        "No approval is given until the Committee approves in writing. A "
        "request not answered in time is deemed approved."
    ),
    (
        "If the Committee fails to act within 30 days, the plans are "
        "deemed approved. If the Board fails to act within 30 days, the "
        "plans are deemed denied."
    ),
    "A <thing> not answered in time is deemed approved.",
    "If <body> fails to act <when>, the request is deemed approved.",
    "No response within the review period shall be deemed approval.",
    "No decision of the Board within 30 days is a denial.",
    "No answer counts as approval.",
    ("The request must state the color. If it says nothing, it is denied."),
    (
        "The Board writes to the owner. If it gets no answer in 30 days, "
        "the request is denied."
    ),
    (
        "The Board may put a question to the owner. If it is not answered "
        "in 10 days, the request is denied."
    ),
    "If the owner says nothing for 30 days, the request is denied.",
    "If the owner is silent for 30 days, the request is denied.",
    "If the Committee says nothing of color, the request is denied.",
    ("If the Committee does nothing for 30 days, the request is not denied."),
    "If the owner misses the deadline, the request is denied.",
    "If the deadline is met, the request is approved.",
    (
        "Unless the Committee fails to answer within 30 days, the request "
        "is deemed denied."
    ),
    ("Unless the owner answers within 30 days, the request is deemed denied."),
    (
        "Unless the Committee approves the request within 30 days, it is "
        "deemed approved."
    ),
    ("Unless the Committee denies the request within 30 days, it is deemed denied."),
    "Unless the Committee denies the request, it is deemed approved.",
    ("Unless no answer is given within 30 days, the request is deemed denied."),
    "An owner may not treat silence for 45 days as consent.",
    "No owner may treat silence for 45 days as consent.",
    ("An owner may treat silence for 45 days as consent only for a fence."),
    "Silence never approves a request.",
    "Silence approves no request.",
    "A request never left unanswered is deemed approved.",
    "A request that is never denied is approved.",
    "If a request is never unanswered, it is deemed approved.",
    "If the request is approved in a meeting, it is granted.",
    (
        "If the Committee does not respond within 30 days, the request is "
        "deemed approved in a meeting."
    ),
    ("If the Committee does not respond within 30 days, the owner has no approval."),
    (
        "If the Committee does not respond within 30 days, the owner has "
        "the right to approval."
    ),
    (
        "If the Committee does not respond within 30 days, the owner "
        "should not treat the request as approved."
    ),
    (
        "If the Committee does not respond within 30 days, the decision is "
        "not an approval."
    ),
    (
        "If the Committee does not respond within 30 days, the decision of "
        "the manager is an approval."
    ),
    (
        "The Committee shall respond within 30 days, after which the "
        "request is not deemed approved."
    ),
    (
        "The Committee shall respond within 30 days, after which the owner "
        "may ask for approval."
    ),
    "If 30 days pass before the owner responds, the request is denied.",
    "When the review period ends, the request is approved.",
    ("If the Committee is not silent for 30 days, the request is approved."),
    ("If the Committee never misses the deadline, the request is approved."),
    "In the absence of an approval, the request is denied.",
    "In the absence of a denial, the request is denied.",
    "In the absence of a decision, the request is not denied.",
    "A form not answered within 30 days is deemed approved if complete.",
    ("An appeal goes to the Board. If it is not decided within 30 days, it is denied."),
    (
        "The owner may appeal to the Board. If the Board does not respond "
        "within 30 days, the request is deemed denied."
    ),
    (
        "A lease goes to the Board. If it is not answered within 30 days, "
        "it is approved."
    ),
    (
        "A tenant must be named to the Board. If the Board does not "
        "respond within 30 days, the application is deemed approved."
    ),
    (
        "A fine is set at a hearing. If the Board does not respond within "
        "30 days, it is deemed approved."
    ),
    (
        "If the Committee does not approve the request in a month, the "
        "request is returned to the owner."
    ),
    (
        "If the Board fails to respond in 30 days to an owner's appeal, "
        "the request is approved."
    ),
    (
        "If the Board or the owner fails to respond within 30 days, the "
        "request is denied."
    ),
    (
        "If the owner or the Board fails to respond within 30 days, the "
        "request is denied."
    ),
    (
        "The owner and the Committee must answer within 30 days. If it "
        "does not, the request is denied."
    ),
    (
        "If the Committee fails to respond within 30 days after the owner "
        "answers its questions, the request is approved."
    ),
    (
        "The Committee's failure to respond within 30 days is not to be "
        "treated as approval."
    ),
    ("The Committee's failure to enforce a rule within 30 days is deemed approval."),
    ("The Committee's failure to act on a violation within 30 days is deemed consent."),
    "Failure to act within 30 days of approval is a denial.",
    ("If work is not begun within 30 days of approval, the approval is deemed denied."),
    "If work is not begun within 30 days, the request is deemed denied.",
    "A request not completed within 30 days is deemed denied.",
    "A request not paid for within 30 days is deemed denied.",
    "A request not resubmitted within 30 days is deemed denied.",
    "A request pending the owner's reply for 30 days is deemed denied.",
    "An incomplete request is deemed denied.",
    ("If the request is not complete within 30 days, it is deemed denied."),
    (
        "If a response is not received from the owner within 30 days, the "
        "request is denied."
    ),
    ("If the response is late, the owner may ask that the request be approved."),
    ("Within 30 days the Committee shall deem the request approved or denied."),
    (
        "If the Committee fails to respond within 30 days, the request "
        "shall be deemed approved or denied by the Board."
    ),
    (
        "If the Committee fails to respond within 30 days, the request "
        "shall be deemed approved by the Committee but not by the Board."
    ),
    (
        "If the Committee fails to respond within 30 days, the request is "
        "neither approved nor denied."
    ),
    (
        "If the Committee fails to respond within 30 days, a new request "
        "is deemed approved."
    ),
    (
        "If the Committee fails to respond within 30 days, the first "
        "request is deemed denied and the second approved."
    ),
    "The Committee may let silence stand as approval.",
    "Silence by the Committee is sometimes approval.",
    "Silence of the owner for 30 days is consent.",
    "The owner's silence for 30 days is consent.",
    "Unless silence is approval, the request is denied.",
    "If silence is not approval, the request is denied.",
    (
        "The Committee shall respond within 30 days or explain why the "
        "request is not deemed approved."
    ),
    (
        "If the Committee is not unable to act within 30 days, the request "
        "is deemed approved."
    ),
    ("If thirty days have not passed without a decision, the request is approved."),
    ("If the period has not expired without action, the request is denied."),
    (
        "No more than 30 days may pass without a decision, or the request "
        "is not approved."
    ),
    ("If the Committee fails to deny a request within 30 days, that is no approval."),
    (
        "If the Committee fails to respond within 30 days, consent is "
        "taken as refused by some."
    ),
    "A request is deemed approved when 30 days pass without a denial.",
    (
        "If the Committee fails to respond within 30 days, the owner may "
        "treat the request as approved only after a hearing."
    ),
    (
        "The request is deemed approved if the Committee does not respond "
        "within 30 days. The Committee may extend this time unless the "
        "request is deemed approved."
    ),
    (
        "If the Committee does not respond within 30 days, it is deemed to "
        "have not approved the request."
    ),
    (
        "If the Committee does not respond within 30 days, it is deemed to "
        "have approved no request."
    ),
    (
        "If the Committee does not respond within 30 days, it is deemed to "
        "have considered the request."
    ),
    ("A request to change an approval not answered within 30 days is deemed approved."),
    (
        "If no objection is sent by the owner's neighbors within 30 days, "
        "the plans are deemed approved."
    ),
    ("If no objection is made within 30 days, the plans are deemed approved."),
    "In the event of silence for 30 days, the request is not approved.",
    ("In the event of the owner's silence for 30 days, the request is denied."),
    "After silence the Board may approve the request.",
    "Thirty days of silence is no approval.",
    "Delay by the owner beyond 30 days is a denial.",
    "The owner's delay beyond 30 days is deemed a denial.",
    "Any delay beyond 30 days is deemed a denial.",
    (
        "If the Committee cannot be reached within 30 days, the request is "
        "deemed approved."
    ),
    (
        "If the Committee cannot deny a request within 30 days, the owner "
        "is deemed to have approval of the fence."
    ),
    (
        "If the Committee has yet to be formed within 30 days, the request "
        "is deemed approved."
    ),
    (
        "The Committee is deemed to have approved a request only if it has "
        "not acted within 30 days of a second notice."
    ),
    (
        "The Committee is not deemed to have approved a request on which "
        "it has not acted within 60 days."
    ),
    (
        "The Committee is deemed to have approved a request on which it "
        "has acted within 60 days."
    ),
    (
        "The Board is deemed to have denied a request which the owner has "
        "not completed within 60 days."
    ),
    (
        "Approval shall not be deemed granted if the Committee fails to "
        "respond within 45 days."
    ),
    ("Approval shall be deemed granted if the owner fails to respond within 45 days."),
    ("Approval shall be deemed granted if the Committee responds within 45 days."),
    (
        "Approval shall be deemed granted unless the Committee fails to "
        "respond within 45 days."
    ),
    ("Consent is deemed refused unless the Board does not reply within 30 days."),
    (
        "If the Committee does not answer promptly, the owner may ask that "
        "the request be granted."
    ),
    (
        "If the Committee does not respond within 30 days, the request "
        "becomes subject to approval by the Board."
    ),
    ("If the Committee does not respond within 30 days, the result is not approval."),
    (
        "If the Committee does not respond within 30 days, the request is "
        "denied approval unless the Board acts."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "given approval by a vote of the owners."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "not given approval."
    ),
    "If a request is pending, it is denied.",
    ("A request neither approved nor denied within 30 days is deemed neither."),
    ("A request neither unanswered nor denied within 30 days is approved."),
    (
        "Failing an approval within 30 days, the request goes to the Board "
        "and is denied by it."
    ),
    "Failing the owner's reply within 30 days, the request is denied.",
    "For want of a fee within 30 days, the request is denied.",
    ("If the Committee lets the owner's time pass, the request is denied."),
    (
        "The Committee may take longer than 30 days. In that event the "
        "request is not deemed denied."
    ),
    ("If the Committee takes no longer than 30 days, the request is approved."),
    ("If the Committee gives a decision within 30 days, the request is approved."),
    ("If the Committee does nothing but ask for samples, the request is denied."),
    (
        "If thirty days pass and the owner has not answered, the request "
        "is deemed denied."
    ),
    (
        "If thirty days pass and the Committee has acted, the request is "
        "deemed approved."
    ),
    "If the Committee is late with its fee, the request is denied.",
    "If the owner is late with the plans, the request is denied.",
    (
        "If nothing is heard from the owner within 45 days, the request is "
        "deemed denied."
    ),
    "If nothing is heard within 45 days, the request is deemed denied.",
    (
        "The request is not lost and deemed denied if no decision is made "
        "within 60 days."
    ),
    "A request left without a fence for 60 days is denied.",
    ("If the reviewers do not agree within 30 days, the request is denied."),
    ("If thirty days pass and no appeal has been made, the denial is approved."),
    (
        "If the thirty days allowed for work pass and the Committee has "
        "not acted, the work is approved."
    ),
    "If the Committee says yes in 45 days, the request is approved.",
    "After that period the application is deemed denied.",
    "If the review takes longer, the plan is not approved.",
)

# True, and lost since the rule was made stricter: the silence is nobody's by name,
# or a sentence beside it is not on the short list.
LOST = (
    (
        "In the absence of a written decision within 45 days, the request "
        "shall be deemed disapproved."
    ),
    (
        "Absent a written response within six weeks, the proposed "
        "improvement shall be considered approved."
    ),
    ("If thirty days pass without a decision, the application is considered denied."),
    ("Lack of a response within the review period shall be deemed approval."),
    "No response within 30 days means denial.",
    "Silence for 30 days means that the request is approved.",
    (
        "The manager tells the owner within 7 days whether anything is "
        "missing. The Committee decides within 20 days. A request it "
        "leaves undecided is considered refused."
    ),
    (
        "If an owner does not receive a decision within 45 days, the "
        "request is deemed denied."
    ),
    "Silence at the end of the review is a rejection of the filing.",
    "If it never comes to see the home, its consent is assumed.",
    (
        "No building, fence or wall shall be erected until the plans have "
        "been submitted to and approved in writing by the Committee. If "
        "the Committee fails to respond within 30 days, the plans shall be "
        "deemed approved."
    ),
    (
        "An owner must have the written approval of the architectural "
        "committee before changing the outside of a home. If the committee "
        "does not act within 30 days, the request is deemed approved."
    ),
    (
        "If a response has not been received within 30 days, the request "
        "is considered approved."
    ),
    (
        "If neither approval nor denial is given within 30 days, the "
        "request is deemed approved."
    ),
    "Without a written decision within 45 days, the request is refused.",
    (
        "The Committee's approval or disapproval shall be in writing. If "
        "the Committee fails to approve or disapprove within 30 days, the "
        "plans are deemed approved."
    ),
    "If no answer comes within six weeks, the application is refused.",
    "If there is no decision after 30 days, the plan is approved.",
    "If the thirty days end without a decision, the request is granted.",
    ("When the thirty days have passed without a decision, the request is approved."),
    "An owner may treat silence for 45 days as consent.",
    "Silence for sixty days denies the request.",
    (
        "Every request gets a decision within 40 days. One not decided by "
        "then is refused."
    ),
    "No reply within 30 days means the request is approved.",
    "In the absence of a decision, the request is denied.",
    (
        "The Committee has 60 days for its review. When those 60 days are "
        "over, the request is deemed denied."
    ),
    ("If either period passes without an answer, the request is approved."),
    (
        "If the Board does not respond within 30 days, the request is "
        "deemed denied. The owner may appeal to the Board of Directors."
    ),
    "The absence of a reply after 45 days is consent.",
    "Failure to give a decision within the period counts as refusal.",
    ("If the owner has had no reply after 30 days, the change is approved."),
    (
        "The Committee will be deemed to have approved the plans if it "
        "does not respond within 30 days."
    ),
    (
        "Once 45 days have gone by with no answer, the owner may treat the "
        "request as granted."
    ),
    ("If a decision is not handed down within 40 days, the request is deemed refused."),
    (
        "When twelve weeks go by and no answer has been given, the "
        "application is refused."
    ),
    ("Unless a decision is given within 45 days, the application is deemed rejected."),
    ("If a reply is not mailed to the owner within thirty days, approval is presumed."),
    "The plans are approved if no answer is given within three weeks.",
    (
        "If no decision is mailed within 30 days after the plans are "
        "received, the plans are approved as submitted."
    ),
    ("The request is lost and deemed denied if no decision is made within 60 days."),
    (
        "If there has been no decision by the end of the period, the "
        "request counts as rejected."
    ),
    (
        "When 45 days have passed and no decision has been made, the "
        "application is denied."
    ),
    ("A request not answered in time is deemed approved. A plan needs approval."),
    "Where 30 days pass in silence, the plan stands approved.",
    "Silence at the end of the review is a refusal of the application.",
    ("If the Committee never inspects the property, its approval is presumed."),
    "Silence for 45 days counts as consent.",
    "After 60 days with no decision, it is treated as granted.",
    "Silence is deemed denial. The Board may later approve it.",
    "If no answer is given for 45 days, the request is approved.",
    ("Until the Board answers, nothing is owed. Silence is deemed approval."),
    ("Provided that it is complete, a request left open is deemed approved."),
    ("Where approval is required, silence for 30 days is deemed approval."),
    "It is deemed approved. If work is not begun, the owner asks again.",
    "It is approved. If work is not begun, the owner asks again.",
    ("After that, a request that is still pending has the consent of the Board."),
    "If Dr. Hale does not answer, the request is deemed approved.",
    "It is deemed approved by the Board. If work stops, ask again.",
    "It is deemed approved in 45 days. Only the Board may add one.",
    "It is deemed denied under Rule 7.2. If work began, it stops.",
    "It is deemed approved for a fee of $25.00. If unpaid, ask.",
    "It is deemed approved in time. “Work” is building, if begun.",
    "It is deemed approved. (b) If work stops, ask again.",
    "It is deemed approved. 2. If work stops, ask again.",
    "It is deemed approved by the ARC. If work stops, ask again.",
    "If no response is given within 60 days, the plans are approved.",
    "When no decision is made in time, the change is treated as denied.",
    (
        "A request not answered in time is deemed approved. Silence for 45 "
        "days counts as consent."
    ),
    ("A request not answered in time is deemed approved. If work stops, ask again."),
    (
        "A request not answered in time is deemed approved. Only the Board "
        "may end it, if asked."
    ),
    ("A request not answered in time is deemed approved. In no case is a fee owed."),
    ("A request not answered in time is deemed approved. The fee is $25.00."),
    ("A request not answered in time is treated as denied. The Board may review it."),
    ("A request not answered in time is deemed approved. The Board is told."),
    (
        "The Committee must answer within 30 days. If no response is given "
        "within that time, the request is deemed approved."
    ),
    (
        "The Board shall respond to each request within 45 days. Silence "
        "is deemed a denial."
    ),
    (
        "A request not answered in time is deemed approved. The Board "
        "shall respond within 45 days."
    ),
)

ONE_SENTENCE = tuple(
    (sentence, means) for sentence, means in TRUE if ". " not in sentence
)


@pytest.mark.parametrize(("sentence", "means"), TRUE)
def test_an_ordinary_sentence_keeps_its_side(sentence: str, means: str) -> None:
    """protects=what a declaration plainly says of silence is shown to the
    staff, in the many words that declarations have for it;
    fails_when=one of them is lowered to `other`, or read as the other side;
    no_claim=these are made-up sentences, and other true ones are lost.
    """
    assert silence_meaning(sentence) == means
    assert silence_meaning_in(sentence, sentence) == means


@pytest.mark.parametrize("sentence", FALSE)
def test_a_sentence_close_to_a_true_one_says_nothing(sentence: str) -> None:
    """protects=nobody is told that silence approves, or denies, by a
    sentence that takes it back, sets a condition, speaks of an answer that
    came, or speaks of an appeal, a lease or an owner's own silence;
    fails_when=one of them is read as approved or as denied;
    no_claim=the last part of a few is true, and is lost with the first.
    """
    assert silence_meaning(sentence) == "other"
    assert silence_meaning_in(sentence, sentence) == "other"


@pytest.mark.parametrize("sentence", LOST)
def test_a_true_sentence_that_names_nobody_or_has_company_is_lost(
    sentence: str,
) -> None:
    """protects=what the stricter rule costs is written down;
    fails_when=one of them gives a side, and this list no longer says what is so;
    no_claim=these are not all. A person reads the sentence.
    """
    assert silence_meaning_in(sentence, sentence) == "other"


@pytest.mark.parametrize(("sentence", "means"), ONE_SENTENCE)
def test_no_part_takes_in_a_word_that_is_not_known(sentence: str, means: str) -> None:
    """protects=each part is made of its own words alone, so that a word that
    takes the side back is seen wherever it stands;
    fails_when=one of the words is passed over at any place of a sentence;
    no_claim=nothing more.
    """
    assert silence_meaning(sentence) == means
    words = sentence.removesuffix(".").split()
    for word in ("not", "never", "hardly", "if", "until", "but", "may", "only"):
        for place in range(len(words) + 1):
            said = " ".join([*words[:place], word, *words[place:]])
            assert silence_meaning(f"{said}.") == "other", said


@pytest.mark.parametrize(("sentence", "means"), ONE_SENTENCE)
def test_what_stands_beside_an_ordinary_sentence_is_read(
    sentence: str, means: str
) -> None:
    """protects=a limit or the other side in the next sentence takes back
    each of the ordinary sentences too, though only that one is quoted;
    fails_when=the section is read no further than the sentence;
    no_claim=nothing more.
    """
    other = {"approved": "denied", "denied": "approved"}[means]
    for beside in (
        "This applies only if the owner asks again.",
        "Unless the Board meets, it stands.",
        "The owner must first give a second written notice.",
        "In no event is a fence approved by silence.",
        f"A request not answered in time is deemed {other}.",
    ):
        assert silence_meaning_in(sentence, f"{sentence} {beside}") == "other"
    known = (
        f"The owner may ask the Board to review the result. {sentence} "
        "Work begun without approval may be removed."
    )
    assert silence_meaning_in(sentence, known) == means
    unknown = f"Plans go to the Board. {sentence}"
    assert silence_meaning_in(sentence, unknown) == "other"


@pytest.mark.parametrize("means", ["approved", "denied"])
def test_a_sentence_that_leans_is_read_with_the_duty_before_it(means: str) -> None:
    """protects="if it does not" and "after that month" say nothing alone, and
    say what silence does right after a duty to answer in a time;
    fails_when=one is read with another sentence between, before or in the
    place of the duty, or is lost where the duty stands;
    no_claim=a duty in another section is not seen, and the sentence is lost.
    """
    duty = "The Committee must answer within one month."
    for leaning in (
        f"If it does not, the request is deemed {means}.",
        f"After that month the request is deemed {means}.",
        f"Otherwise the request is deemed {means}.",
    ):
        assert silence_meaning_in(leaning, f"{duty} {leaning}") == means
        assert silence_meaning_in(leaning, leaning) == "other"
        assert silence_meaning_in(leaning, f"{leaning} {duty}") == "other"
        for not_a_duty in (
            "The owner must begin work within one month.",
            "The Committee may answer within one month.",
            "The Committee need not answer within one month.",
        ):
            assert silence_meaning_in(leaning, f"{not_a_duty} {leaning}") == "other"
            between = f"{duty} {not_a_duty} {leaning}"
            assert silence_meaning_in(leaning, between) == "other"
