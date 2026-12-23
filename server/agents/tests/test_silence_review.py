"""What two rounds of an independent review found that `silence_meaning_in` of
agents/silence.py read backwards, and more of the same kinds in other
words (criterion 5 of docs/specs/m4-8-architectural-request-agent.md): a reply
that a body was to receive, a duty that names nobody, a silence that is another's,
a neighbor that limits the result, and another matter than a building request.

No test here has a database, and none calls a model.
"""

import pytest

from agents.silence import silence_meaning_in

SAYS_NOTHING = (
    # From the review: six earlier findings.
    ("Failure of the Committee to respond shall not be construed as approval."),
    ("Failure of the Committee to respond shall not be construed as a denial."),
    "Silence shall not, under any circumstances, constitute approval.",
    "Silence shall not constitute or be construed as approval.",
    (
        "A request not answered in 30 days shall be deemed approved so "
        "long as it complies with the Design Guidelines."
    ),
    (
        "A request not answered in 30 days shall be deemed approved to the "
        "extent it complies with the Design Guidelines."
    ),
    ("A request not answered in 30 days is deemed approved once the owner asks again."),
    ("A request not answered in 30 days is deemed approved when the Board so votes."),
    ("A request not answered in 30 days is deemed approved until the Board meets."),
    (
        "A request not answered in 30 days is deemed approved, but not for "
        "a structure over six feet."
    ),
    (
        "Each owner agrees that neither the silence of the Committee nor "
        "its delay shall be deemed an approval."
    ),
    ("No fence or wall shall be deemed approved because the Committee is silent."),
    "Nothing herein shall be deemed an approval.",
    (
        "A request not answered in 30 days is deemed approved. In no event "
        "shall a request for a fence be deemed approved."
    ),
    (
        "A request not answered in 30 days is deemed approved. This "
        "applies only if the owner asks again."
    ),
    (
        "If the Committee does not respond, it shall be deemed to have "
        "waived its right to disapprove."
    ),
    (
        "If the Committee does not respond within 30 days, it shall be "
        "deemed to have waived its right to approve the request."
    ),
    # From the review: owner's or another's silence.
    (
        "If no response is received by the Committee within 10 days, the "
        "request is deemed denied."
    ),
    (
        "If no reply is received by the Board within 14 days, the "
        "application is deemed denied."
    ),
    (
        "If a response has not been received by the Committee within 10 "
        "days, the request shall be deemed denied."
    ),
    (
        "If an answer is not received by the manager within 10 days, the "
        "application is denied."
    ),
    (
        "No response received by the Committee within 10 days means the "
        "request is denied."
    ),
    (
        "If no written response is received by the Association within 30 "
        "days, the request is deemed approved."
    ),
    (
        "The Committee may ask the owner for more plans. A reply is due "
        "within 10 days. Otherwise the request is deemed denied."
    ),
    (
        "The Committee may ask the owner for a sample. A response is due "
        "within 10 days. Otherwise the request is denied."
    ),
    (
        "The Committee may write to the owner once. An answer must be "
        "given within 10 days. Otherwise the request is denied."
    ),
    (
        "The Committee may ask the applicant to explain. The response "
        "shall be sent within 14 days. Failing that, the application is "
        "deemed denied."
    ),
    (
        "The Committee returns an incomplete application to the owner. If "
        "no response is received within 30 days, the application is deemed "
        "denied."
    ),
    (
        "The manager sends the owner a list of what is missing. If there "
        "is no response within 10 days, the request is deemed denied."
    ),
    (
        "The manager emails the resident. If no reply is received within "
        "10 days, the request is deemed denied."
    ),
    (
        "The Committee asks the neighbors. No answer in 10 days means the "
        "request is approved."
    ),
    (
        "The Committee asks the neighbors first. If no response is "
        "received within 10 days, the request is deemed approved."
    ),
    (
        "The Committee sends the plans to the neighbors. If there is no "
        "reply within 10 days, the request is deemed approved."
    ),
    (
        "The file goes to the county. If it does not respond within 30 "
        "days, the request is deemed approved."
    ),
    (
        "The Association sends the plans to the city. If it does not "
        "respond within 30 days, the request is deemed approved."
    ),
    (
        "The Committee may send back a request for a color chip. If that "
        "request is not answered within 10 days, the application is deemed "
        "denied."
    ),
    (
        "The Committee may write once for samples. If it is not answered "
        "within 10 days, the request is denied."
    ),
    (
        "The owner's contractor gets a letter from the manager. If it does "
        "not reply within 10 days, the request is deemed denied."
    ),
    (
        "The Committee may call the contractor. If no answer comes within "
        "10 days, the request is denied."
    ),
    (
        "The Committee may put a hold on the file and tell the owner why. "
        "If no response comes within 30 days, the request is deemed denied."
    ),
    (
        "The manager mails the owner a form to sign. If no reply comes "
        "within 10 days, the request is denied."
    ),
    (
        "The Committee may set a meeting with the owner. If there is no "
        "reply within 10 days, the request is denied."
    ),
    "Without a reply within 10 days the request is deemed denied.",
    ("If the applicant does not respond within 10 days, the request is deemed denied."),
    ("If the owner fails to answer within 10 days, the request is deemed denied."),
    ("If the Committee gets no reply within 10 days, the request is deemed denied."),
    (
        "If the Committee has received no reply within 10 days, the "
        "request is deemed denied."
    ),
    (
        "If the Committee has not received an answer within 10 days, the "
        "request is deemed denied."
    ),
    ("If the Committee hears nothing within 10 days, the request is deemed denied."),
    (
        "If no response is made to the Committee within 10 days, the "
        "request is deemed denied."
    ),
    ("If no response is given to it within 10 days, the request is denied."),
    ("If the request is ignored by the neighbors for 10 days, it is approved."),
    (
        "If neither the owner nor the Committee responds within 30 days, "
        "the request is denied."
    ),
    ("If no objection is received within 30 days, the request is deemed approved."),
    (
        "The Committee tells the neighbors of each plan. If no objection "
        "is received by the Committee within 10 days, the request is "
        "deemed approved."
    ),
    (
        "If no objection is received by the Board within 10 days, the "
        "plans are deemed approved."
    ),
    # From the review: other matters.
    (
        "An owner may ask the Board for a copy of the records. If the "
        "Board does not respond within 10 days, the request is deemed "
        "denied."
    ),
    (
        "Owners may ask to reserve the clubhouse. If the Board does not "
        "respond within 10 days, the request is deemed denied."
    ),
    (
        "An owner may ask for a parking space. If the manager does not "
        "respond within 10 days, the request is deemed denied."
    ),
    (
        "An owner may ask to pay dues late. If the Board does not respond "
        "within 30 days, the request is deemed denied."
    ),
    (
        "An owner may ask to keep a third dog. If the Board does not "
        "respond within 30 days, the request is deemed approved."
    ),
    (
        "The Board may change the rules after 30 days' notice. If the "
        "Board does not act within 60 days, the proposed change is deemed "
        "denied."
    ),
    (
        "If the Committee does not inspect the lot within 30 days, the "
        "improvement is deemed approved."
    ),
    (
        "When the work is finished the owner tells the Committee. If the "
        "Committee does not inspect the property within 30 days, the work "
        "is deemed approved."
    ),
    (
        "When the work is finished the owner tells the Committee. If the "
        "Committee does not inspect the property within 30 days, the "
        "improvement is deemed approved."
    ),
    (
        "When the work is done the owner tells the Committee. If the "
        "Committee does not respond within 30 days, the improvements are "
        "deemed approved."
    ),
    (
        "An owner may ask the insurer to pay a claim. If it does not "
        "respond within 30 days, the request is denied."
    ),
    (
        "If the Association does not respond within 10 days, the request "
        "is deemed denied. The request is for records."
    ),
    (
        "A buyer asks the Board for a certificate. If the Board does not "
        "respond within 10 days, the request is deemed approved."
    ),
    (
        "The seller offers the home to the Association first. If the "
        "Association does not respond within 30 days, the proposal is "
        "deemed refused."
    ),
    (
        "The seller offers the home to the Association first. If the "
        "Association does not respond within 30 days, consent is deemed "
        "given."
    ),
    (
        "If the Declarant does not respond within 30 days, the request is "
        "deemed approved. The Declarant's right ended in 2010."
    ),
    # From the review: neighbours that limit.
    (
        "A request not answered in 30 days is deemed approved. The owner "
        "must first ask again."
    ),
    (
        "A request not answered in 30 days is deemed approved. The owner "
        "must send a reminder on day 30."
    ),
    (
        "A request not answered in 30 days is deemed approved. A reminder "
        "must be sent by certified mail."
    ),
    (
        "An owner must send a reminder after 20 days. A request not "
        "answered in 30 days is deemed approved."
    ),
    (
        "A request not answered in 30 days is deemed approved. No work may "
        "begin until the Committee has signed the plans."
    ),
    (
        "A request not answered in 30 days is deemed approved. No work may "
        "begin without written permission from the Committee."
    ),
    (
        "A request not answered in 30 days is deemed approved. No work may "
        "start until written authorization is issued."
    ),
    (
        "A request not answered in 30 days is deemed approved. The owner "
        "may not build until a permit is issued by the Committee."
    ),
    (
        "A request not answered in 30 days is deemed approved. Work may "
        "not start until the owner has a letter from the Committee."
    ),
    (
        "A request not answered in 30 days is deemed approved. The "
        "Committee may extend the time by 30 days."
    ),
    (
        "A request not answered in 30 days is deemed approved. The "
        "Committee may extend this period by written notice to the owner."
    ),
    (
        "A request not answered in 30 days is deemed approved. The 30 days "
        "do not begin until the owner pays the review fee."
    ),
    (
        "A request not answered in 30 days is deemed approved. The time "
        "does not run until the file is complete."
    ),
    (
        "A request not answered in 30 days is deemed approved. The time "
        "stops while the Committee waits for the owner."
    ),
    ("A request not answered in 30 days is deemed approved. Fences are never allowed."),
    (
        "A request not answered in 30 days is deemed approved. Fences need "
        "a vote of the Board."
    ),
    (
        "A request not answered in 30 days is deemed approved. A fence "
        "needs a vote of the owners in every case."
    ),
    (
        "A request not answered in 30 days is deemed approved. Structures "
        "over six feet always need a written vote."
    ),
    (
        "A request not answered in 30 days is deemed approved. Sheds and "
        "fences are prohibited."
    ),
    (
        "A request not answered in 30 days is deemed approved. The "
        "foregoing is limited to paint."
    ),
    (
        "A request not answered in 30 days is deemed approved. The "
        "foregoing does not extend to fences."
    ),
    (
        "A request not answered in 30 days is deemed approved. The "
        "foregoing is for paint only."
    ),
    (
        "A request not answered in 30 days is deemed approved. The rule "
        "above is for paint only."
    ),
    (
        "A request not answered in 30 days is deemed approved. The first "
        "sentence does not cover fences."
    ),
    (
        "A request not answered in 30 days is deemed approved. Fences are "
        "outside this rule."
    ),
    (
        "A request not answered in 30 days is deemed approved. A fence is "
        "a different matter."
    ),
    ("A request not answered in 30 days is deemed approved. Section 8 governs fences."),
    (
        "A request not answered in 30 days is deemed approved. Section 8 "
        "controls where the two differ."
    ),
    (
        "A request not answered in 30 days is deemed approved. In no event "
        "may a fence be built on this basis."
    ),
    (
        "A request not answered in 30 days is deemed approved. No "
        "structure may violate the Design Guidelines."
    ),
    (
        "A request not answered in 30 days is deemed approved. All work "
        "must comply with the Design Guidelines."
    ),
    (
        "A request not answered in 30 days is deemed approved. An owner "
        "who builds on this basis does so at the owner's risk."
    ),
    (
        "A request not answered in 30 days is deemed approved. The "
        "Committee may still say no at any time."
    ),
    (
        "A request not answered in 30 days is deemed approved. The Board "
        "may reverse the result within 60 days."
    ),
    (
        "A request not answered in 30 days is deemed approved. The Board "
        "may set aside the result."
    ),
    ("A request not answered in 30 days is deemed approved. Repealed in 2019."),
    (
        "A request not answered in 30 days is deemed approved. Superseded "
        "by Amendment 3."
    ),
    (
        "A request not answered in 30 days is deemed approved. The members "
        "struck the sentence above in 2019."
    ),
    ("A request not answered in 30 days is deemed approved. Not so for fences."),
    ("A request not answered in 30 days is deemed approved. Not for fences."),
    (
        "A request not answered in 30 days is deemed approved. Only paint "
        "falls under this rule."
    ),
    (
        "A request not answered in 30 days is deemed approved. If the "
        "owner has not paid the fee, the time does not run."
    ),
    (
        "A request not answered in 30 days is deemed approved. If it is "
        "for a fence, a vote is needed."
    ),
    (
        "A request not answered in 30 days is deemed approved. For a fence "
        "the Board must vote."
    ),
    (
        "A request not answered in 30 days is deemed approved. In the case "
        "of a fence the owner waits for a letter."
    ),
    (
        "A request not answered in 30 days is deemed approved. Where a "
        "fence is asked for, the Board has to vote."
    ),
    (
        "A request not answered in 30 days is deemed approved. When the "
        "owner owes dues, the clock stops."
    ),
    (
        "A request not answered in 30 days is deemed approved. An owner "
        "who owes dues has no such right."
    ),
    (
        "A request not answered in 30 days is deemed approved. Owners who "
        "owe dues are not covered."
    ),
    (
        "A request not answered in 30 days is deemed approved. To rely on "
        "it, the owner must send a letter to the Board."
    ),
    (
        "A request not answered in 30 days is deemed approved. Before work "
        "starts the owner must tell the Board, which may stop it."
    ),
    (
        "A request not answered in 30 days is deemed approved. Before "
        "relying on this, the owner must ask the Board."
    ),
    (
        "A request not answered in 30 days is deemed approved. Notice must "
        "be sent to the Board, and the Board has ten more days."
    ),
    (
        "A request not answered in 30 days is deemed approved. The Board "
        "then has ten more days to say no."
    ),
    (
        "A request not answered in 30 days is deemed denied. The owner may "
        "start work after a second month."
    ),
    (
        "A request not answered in 30 days is deemed denied. The Board "
        "must then look at it."
    ),
    (
        "A request not answered in 30 days is deemed denied. The Committee "
        "may extend the time by 30 days."
    ),
    (
        "A request not answered in 30 days is deemed denied. Paint in a "
        "listed color is allowed at once."
    ),
    (
        "No fence shall be built until the Committee has signed the plans. "
        "A request not answered in 30 days is deemed approved."
    ),
    (
        "All plans must be signed by two members of the Committee. A "
        "request not answered in 30 days is deemed approved."
    ),
    (
        "Fences are governed by section 8. A request not answered in 30 "
        "days is deemed approved."
    ),
    (
        "The next sentence is for paint only. A request not answered in 30 "
        "days is deemed approved."
    ),
    (
        "The old rule read as follows. A request not answered in 30 days "
        "is deemed approved."
    ),
    (
        "The Board voted down this text. A request not answered in 30 days "
        "is deemed approved."
    ),
    (
        "The following is an example of a bad rule. A request not answered "
        "in 30 days is deemed approved."
    ),
    (
        "The following is not the law here. A request not answered in 30 "
        "days is deemed approved."
    ),
    (
        "The following is true of paint alone. A request not answered in "
        "30 days is deemed approved."
    ),
    (
        "The following is no longer in force: A request not answered in 30 "
        "days is deemed approved."
    ),
    (
        "Paint alone is covered here: A request not answered in 30 days is "
        "deemed approved."
    ),
    # From the review: answers that came.
    (
        "If the Committee does not approve the request within 30 days, it "
        "is deemed approved."
    ),
    ("If the request is not approved within 30 days, it is deemed approved."),
    ("If the Committee does not deny the request within 30 days, it is deemed denied."),
    ("If the Committee does not object within 30 days, the request is deemed denied."),
    "If the request is not denied within 30 days, it is deemed denied.",
    "If the Committee is late, the request is approved.",
    "If the Committee takes longer, the request is approved.",
    ("If the Committee never visits the property, the request is approved."),
    "A late request is deemed denied.",
    # From the review: leaning.
    (
        "The Committee must answer within 30 days. If it does not, the "
        "request is not deemed approved."
    ),
    (
        "The owner must answer within 30 days. If it does not, the request "
        "is deemed denied."
    ),
    ("The owner must answer within 30 days. Otherwise the request is deemed denied."),
    ("A decision is sent within 30 days. Otherwise the request is deemed approved."),
    ("The owner will have a reply within 30 days. After that it is approved."),
    (
        "The Committee may ask the owner to come in. The answer is due "
        "within 10 days. If 10 days pass, the request is denied."
    ),
    (
        "The Committee must respond within 30 days. The owner must then "
        "ask again. Otherwise the request is deemed denied."
    ),
    (
        "The Committee must respond within 30 days. The owner must then "
        "pay the fee. If it does not, the request is deemed denied."
    ),
    (
        "The Committee must respond to the owner within 30 days. The owner "
        "has 10 days to pay. After that the request is denied."
    ),
    ("The Committee answers within 30 days. After 10 days the request is approved."),
    "The Board must decide within 30 days. After that it is denied.",
    (
        "The manager writes to the neighbors. The reply is due within 10 "
        "days. Otherwise the request is approved."
    ),
    (
        "The Committee may send the plans to an engineer. A decision is "
        "due within 30 days. Otherwise the request is approved."
    ),
    (
        "The owner gets a letter about what is missing. The response is "
        "due within 14 days. Thereafter the application is deemed denied."
    ),
    # From the review: one sentence.
    (
        "Provided that it is complete, a request not answered within 30 "
        "days is deemed approved."
    ),
    ("Where approval is required, silence for 30 days is deemed approval."),
    ("The request is deemed denied unless the Committee denies it within 30 days."),
    ("The request is deemed approved unless the Committee approves it within 30 days."),
    "The request is deemed denied if not denied within 30 days.",
    "Unless approved within 30 days, the request is deemed approved.",
    ("Unless the Committee denies it within 30 days, the request is denied."),
    (
        "If the Committee does not respond within 30 days, the owner "
        "should have approval."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "approved by June."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "approved within a year."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "approved by the next meeting."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "approved by the Board at the end of the year."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "approved by the Board within 60 days."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "approved by the Board."
    ),
    (
        "If the Committee does not respond within 30 days, the request "
        "will be granted for a fee of $500."
    ),
    ("If the Committee does not respond within 30 days, the silence is denied."),
    ("If the Committee does not respond within 30 days, its rejection is approved."),
    (
        "If the Committee does not respond within 30 days, the denial of "
        "the Committee is approved."
    ),
    (
        "If the Committee does not respond within 30 days, the change of "
        "the rules is approved."
    ),
    (
        "If the Committee does not respond to the owner within 30 days, "
        "the request is approved?"
    ),
    "Is a request not answered within 30 days deemed approved?",
    (
        "If the Committee does not respond within one hundred thirty (30) "
        "days, it is approved."
    ),
    (
        "If the Committee does not respond within sixty (30) days, the "
        "request is deemed approved."
    ),
    "The Committee's failure to object within 30 days is a denial.",
    "The Committee's failure to approve it within 30 days is approval.",
    "Failure to respond within 30 days is deemed a denial.",
    "Failure to respond within 10 days is deemed consent.",
    "Any failure to reply within 10 days means the request is denied.",
    "Failure to answer constitutes consent.",
    "Silence is consent.",
    "Inaction is deemed approval.",
    "No answer means approval.",
    "Lack of a response within 10 days is deemed a denial.",
    "Absence of a reply is deemed consent.",
    "30 days without a reply is a denial.",
    # From the review: failure of whom.
    ("Each neighbor may object. Failure to respond within 10 days is deemed consent."),
    (
        "The Committee writes to the adjoining residents. Failure to "
        "respond within 10 days is deemed approval."
    ),
    (
        "The owner gets a list of open points. Failure to respond within "
        "10 days is deemed a denial."
    ),
    ("The Committee lets the neighbors comment. Silence is deemed consent."),
    (
        "The mortgage lender gets a copy. Failure to respond within 30 "
        "days is deemed approval."
    ),
    (
        "The lender gets a copy of each amendment. Failure to respond "
        "within 30 days is deemed approval."
    ),
    (
        "A copy goes to each first mortgagee. Failure to respond within 30 "
        "days constitutes consent."
    ),
    (
        "The members get a ballot on each amendment. Failure to respond "
        "within 30 days constitutes approval."
    ),
    "The members get a ballot by mail. No answer means consent.",
    # From the review: conflict and place.
    (
        "The Committee must answer within 30 days. Otherwise the request "
        "is deemed approved. Otherwise the request is deemed denied."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "approved. The outcome is denial."
    ),
    (
        "A request not answered in 30 days is deemed approved. The "
        "Committee must answer within 60 days."
    ),
    (
        "A request not answered in 30 days is deemed approved. The "
        "Committee shall respond in 45 days. If it does not, the request "
        "is denied."
    ),
    (
        "A request not answered in 30 days is deemed approved. No fence "
        "shall be built until the plans are approved in writing by the "
        "Committee."
    ),
    (
        "A request not answered in 30 days is deemed approved. The "
        "approval must be in writing."
    ),
    (
        "A request not answered in 30 days is deemed approved. The owner "
        "must have the prior written approval of the Committee before "
        "building a fence."
    ),
    (
        "A request not answered in 30 days is deemed approved. No fence "
        "shall be built without the express written consent of the Board."
    ),
    (
        "A request not answered in 30 days is deemed approved. The "
        "decision shall be given in writing."
    ),
    # .
    (
        "If no answer is received by the Board within 20 days, the plan is "
        "deemed refused."
    ),
    (
        "If no response has been received by the Association in two weeks, "
        "the application is deemed denied."
    ),
    (
        "When no reply is received by the manager within one month, the "
        "request is treated as denied."
    ),
    (
        "Should no response be received by the Committee within 21 days, "
        "the request is deemed denied."
    ),
    (
        "If a reply is not received by the ARC within 14 days, the "
        "application is deemed rejected."
    ),
    (
        "If an answer has not been received by the Board within 15 days, "
        "the request is considered refused."
    ),
    (
        "If within 10 days no reply is received by the Committee, the "
        "request is deemed denied."
    ),
    (
        "A request on which no response is received by the Committee "
        "within 10 days is deemed denied."
    ),
    (
        "A request for which no answer is received by the Board within 30 "
        "days is deemed approved."
    ),
    (
        "The request is deemed denied if no response is received by the "
        "Committee within 10 days."
    ),
    (
        "The request is deemed approved unless a response is received by "
        "the Committee within 10 days."
    ),
    (
        "If 10 days pass and no response is received by the Committee, the "
        "request is deemed denied."
    ),
    (
        "If 14 days pass without a reply received by the Board, the "
        "request is deemed denied."
    ),
    (
        "Unless a reply is received by the Association within 10 days, the "
        "request is deemed denied."
    ),
    (
        "If no written objection is received by the Association within 15 "
        "days, the plans are deemed approved."
    ),
    (
        "If no objection has been received by the manager within 20 days, "
        "the application is approved."
    ),
    "No reply received by the Board within 30 days means approval.",
    (
        "If no response is sent to the Committee within 10 days, the "
        "request is deemed denied."
    ),
    (
        "If no answer is delivered to the Board within 10 days, the "
        "request is deemed denied."
    ),
    (
        "If no response is given to it within 14 days, the application is "
        "deemed rejected."
    ),
    (
        "If neither approval nor denial is received by the Committee "
        "within 30 days, the request is deemed denied."
    ),
    ("If the Board receives no reply within 20 days, the plan is deemed refused."),
    (
        "If the Committee has not received a response within two weeks, "
        "the application is deemed denied."
    ),
    # .
    (
        "The manager writes to the owner. The response is due within 10 "
        "days. If it does not, the request is deemed denied."
    ),
    (
        "The Committee may ask for a survey. A reply shall be given within "
        "14 days. After that period the request is deemed denied."
    ),
    (
        "The Board may put the matter to the neighbors. An answer is due "
        "within 10 days. Thereafter the request is deemed approved."
    ),
    ("A response is due within 10 days. Otherwise the application is deemed denied."),
    (
        "The response must be sent within 15 days. Failing that, the "
        "request is deemed denied."
    ),
    (
        "A written answer must be delivered within 7 days. Otherwise the "
        "request is deemed refused."
    ),
    (
        "A reply is due within 10 days, and if it does not, the request is "
        "deemed denied."
    ),
    ("An answer must be given within 10 days or the request is deemed denied."),
    (
        "A response shall be sent within 10 days, failing which the "
        "request is deemed denied."
    ),
    ("The answer is due within 14 days, after which the application is deemed denied."),
    ("A request is answered within 10 days. Otherwise the request is deemed denied."),
    (
        "Every request gets an answer within 10 days. After that the "
        "request is deemed approved."
    ),
    (
        "The request shall be answered within 10 days. Otherwise the "
        "application is deemed denied."
    ),
    (
        "You will have a decision within 30 days. After that the request "
        "is deemed approved."
    ),
    (
        "The applicant shall receive a reply within 30 days. Otherwise the "
        "request is deemed denied."
    ),
    (
        "The neighbors must reply within 10 days. Otherwise the request is "
        "deemed approved."
    ),
    ("The city must answer within 60 days. Otherwise the request is deemed denied."),
    (
        "The lender must respond within 30 days. If it does not, the "
        "request is deemed approved."
    ),
    (
        "The contractor shall respond within 5 days. Otherwise the request "
        "is deemed denied."
    ),
    (
        "The applicant must respond within 10 days. After that period the "
        "application is deemed denied."
    ),
    (
        "The Committee and the owner must respond within 10 days. "
        "Otherwise the request is deemed denied."
    ),
    (
        "The Committee shall review its records within 30 days. Otherwise "
        "the request is deemed denied."
    ),
    ("The Board must consider within 30 days. Otherwise the request is deemed denied."),
    (
        "The Board must vote within 45 days. If it does not, the "
        "application is deemed approved."
    ),
    # .
    (
        "The manager asks the owner to pick a color. If no answer comes "
        "within 7 days, the request is deemed denied."
    ),
    (
        "The Board sends each neighbor a copy. If nobody answers within 10 "
        "days, the request is deemed approved."
    ),
    ("The adjoining owners are told by mail. Silence for 10 days is deemed consent."),
    (
        "The adjoining owners are told by mail. Their silence for 10 days "
        "is deemed consent."
    ),
    (
        "The first mortgagee is told of the change. Silence for 30 days "
        "constitutes approval."
    ),
    (
        "The first mortgagee is told of the change. If it does not respond "
        "within 30 days, its consent is deemed given."
    ),
    (
        "The bank holding the loan gets a copy. If no answer is given "
        "within 30 days, approval is deemed given."
    ),
    (
        "The plans go to the water district. If it does not answer within "
        "45 days, the plans are deemed approved."
    ),
    (
        "The plans go to the fire marshal. If no decision is made within "
        "20 days, the plans are deemed approved."
    ),
    (
        "The county reviews the drainage. If no decision is given within "
        "60 days, the plans are deemed denied."
    ),
    (
        "The utility company has to agree. If it fails to respond within "
        "30 days, consent is presumed."
    ),
    (
        "The architect of the owner is asked. Failure to reply within 5 "
        "days is deemed a denial."
    ),
    (
        "The surveyor is asked for a line. If there is no reply within 10 "
        "days, the application is denied."
    ),
    "The tenant may object. Inaction for 10 days is deemed approval.",
    (
        "The seller is told. If it does not reply within 10 days, the "
        "request is refused."
    ),
    (
        "The owner is told what is missing. In the absence of a response "
        "within 10 days, the request is denied."
    ),
    (
        "The owner is told what is missing. Absent a reply within 14 days, "
        "the application is deemed denied."
    ),
    (
        "The owner is told what is missing. Lack of an answer within 14 "
        "days constitutes a denial."
    ),
    (
        "The owner is told what is missing. After 14 days without an "
        "answer, the request is deemed denied."
    ),
    (
        "The owner is told what is missing. If 14 days pass without a "
        "reply, the request is deemed denied."
    ),
    (
        "The owner is told what is missing. If the deadline is missed, the "
        "request is deemed denied."
    ),
    ("The owner is told what is missing. Fourteen days of silence is a denial."),
    (
        "The owner is told what is missing. No reply within 14 days means "
        "the request is denied."
    ),
    (
        "The owner is told what is missing. The request is deemed denied "
        "if there is no reply within 14 days."
    ),
    (
        "The owner is told what is missing. Unless an answer is given "
        "within 14 days, the request is deemed denied."
    ),
    (
        "The owner is told what is missing. Upon failure to respond within "
        "14 days, the request is deemed denied."
    ),
    "Silence for 30 days is deemed consent.",
    ("If it does not respond within 30 days, the request is deemed denied."),
    ("If no response is given within 30 days, the request is deemed denied."),
    "If nobody answers within 30 days, the request is deemed approved.",
    "Failure to respond within 30 days constitutes a denial.",
    "In the event of silence for 30 days, the request is deemed denied.",
    ("If Mr. Smith does not respond within 30 days, the request is deemed approved."),
    "If it is not answered within 30 days, it is deemed denied.",
    "If a reply is late, the request is denied.",
    ("If no response to it is sent within 10 days, the request is denied."),
    # .
    (
        "A request not answered in 45 days is deemed approved. The Board "
        "can add 15 days by a letter to the owner."
    ),
    (
        "A request not answered in 45 days is deemed approved. The count "
        "starts when the manager stamps the file."
    ),
    (
        "A request not answered in 45 days is deemed approved. Weekends "
        "and holidays are left out of the count."
    ),
    (
        "A request not answered in 45 days is deemed approved. Pools are "
        "handled by the Board alone."
    ),
    (
        "A request not answered in 45 days is deemed approved. Roofs go to "
        "the members for a vote."
    ),
    ("A request not answered in 45 days is deemed approved. See Amendment 5."),
    (
        "A request not answered in 45 days is deemed approved. Struck by "
        "the members in 2021."
    ),
    "A request not answered in 45 days is deemed approved. Deleted.",
    ("A request not answered in 45 days is deemed approved. Reserved for paint."),
    (
        "A request not answered in 45 days is deemed approved. A court has "
        "held otherwise."
    ),
    (
        "A request not answered in 45 days is deemed approved. State law "
        "gives the Board 90 days."
    ),
    (
        "A request not answered in 45 days is deemed approved. The owner "
        "must be in good standing."
    ),
    (
        "A request not answered in 45 days is deemed approved. A second "
        "letter to the Board is needed."
    ),
    (
        "A request not answered in 45 days is deemed approved. The "
        "Committee must first have met."
    ),
    (
        "A request not answered in 45 days is deemed approved. Until the "
        "Committee is formed the Declarant decides."
    ),
    ("A request not answered in 45 days is deemed approved. The Board may cancel it."),
    (
        "A request not answered in 45 days is deemed approved. Its effect "
        "ends after a year."
    ),
    (
        "A request not answered in 45 days is deemed approved. The "
        "approval must be in writing."
    ),
    (
        "A request not answered in 45 days is deemed approved. The "
        "Committee's decision must be in writing."
    ),
    (
        "A request not answered in 45 days is deemed approved. A plan "
        "needs written approval of the Board."
    ),
    (
        "A request not answered in 45 days is deemed approved. The "
        "Committee must answer within 90 days."
    ),
    (
        "A request not answered in 45 days is deemed denied. A plan in a "
        "listed color may go ahead."
    ),
    (
        "A request not answered in 45 days is deemed denied. The Board may "
        "extend the time once."
    ),
    (
        "A request not answered in 45 days is deemed denied. The count "
        "stops while the owner is away."
    ),
    (
        "A request not answered in 45 days is deemed denied. The next "
        "section changes this for sheds."
    ),
    (
        "This was the rule until 2015. A request not answered in 45 days "
        "is deemed approved."
    ),
    ("The draft said this. A request not answered in 45 days is deemed approved."),
    (
        "Here is what the members turned down. A request not answered in "
        "45 days is deemed approved."
    ),
    (
        "Some associations have such a rule. A request not answered in 45 "
        "days is deemed approved."
    ),
    (
        "What follows is for sheds. A request not answered in 45 days is "
        "deemed approved."
    ),
    ("Lots 1 to 20 only. A request not answered in 45 days is deemed approved."),
    (
        "From 2030 on the rule is this. A request not answered in 45 days "
        "is deemed approved."
    ),
    (
        "An owner in arrears has no rights here. A request not answered in "
        "45 days is deemed approved."
    ),
    (
        "The rule for the pool house is this: A request not answered in 45 "
        "days is deemed approved."
    ),
    # .
    (
        "An owner may ask to see the minutes. If the Board does not "
        "respond within 10 days, the request is deemed denied."
    ),
    (
        "A member may ask to use the pool for a party. If the manager does "
        "not answer within 5 days, the request is deemed approved."
    ),
    (
        "An owner may ask for a payment plan. If the Board does not act "
        "within 30 days, the application is deemed denied."
    ),
    (
        "A member may put a topic on the agenda. If the Board does not "
        "respond within 7 days, the proposal is deemed refused."
    ),
    (
        "Owners may ask for a gate card. If the Association does not reply "
        "within 14 days, the request is deemed denied."
    ),
    (
        "An owner may ask to rent out the home. If the Board does not "
        "respond within 30 days, the application is deemed approved."
    ),
    (
        "The new buyer files a form. If the Association does not act "
        "within 20 days, the application is deemed approved."
    ),
    (
        "The Board may propose a budget. If the Association does not act "
        "within 30 days, the proposal is deemed approved."
    ),
    (
        "The Declarant may add land. If the Association does not respond "
        "within 30 days, the plan is deemed approved."
    ),
    (
        "The owner sends word when the house is built. If the Committee "
        "does not act within 30 days, the project is deemed approved."
    ),
    (
        "When the shed is up the owner calls the manager. If the manager "
        "does not respond within 10 days, the improvement is deemed "
        "approved."
    ),
    (
        "If the Committee does not visit the lot within 30 days, the "
        "improvement is deemed approved."
    ),
    ("If the Committee never inspects the home, its approval is presumed."),
    (
        "If the Board does not come to see the site within 10 days, the "
        "project is deemed approved."
    ),
    (
        "An owner may ask for a hearing. If the Board does not respond "
        "within 10 days, the request is deemed denied."
    ),
    (
        "An owner may contest a fine. If the Board does not decide within "
        "30 days, the request is deemed denied."
    ),
    (
        "If the Board does not respond within 10 days, the request is "
        "deemed denied. The copies cost ten cents a page."
    ),
    (
        "A guest may ask for a pass. If the manager does not respond "
        "within 2 days, the request is deemed denied."
    ),
    # .
    (
        "Provided that it is complete, a request the Committee does not "
        "answer in time is deemed approved."
    ),
    (
        "In that event, if the Committee does not respond within 30 days, "
        "the request is deemed approved."
    ),
    ("After that time, a request the Committee fails to answer is deemed approved."),
    (
        "If the Committee does not respond within thirty (45) days, the "
        "request is deemed approved."
    ),
    (
        "If the Committee does not respond within one hundred (120) days, "
        "the request is deemed denied."
    ),
    (
        "The Committee must respond within 30 days. If the Committee does "
        "not respond within 45 days, the request is deemed approved."
    ),
    (
        "The Committee must respond within 30 days, and a request not "
        "answered within 60 days is deemed denied."
    ),
    (
        "The Committee must answer within 30 days. After 60 days the "
        "request is deemed approved."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "deemed approved. A request not answered within 30 business days "
        "is deemed approved."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "approved by the Board of Directors."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "approved for a fee of $50."
    ),
    (
        "If the Committee does not approve the plans within 30 days, the "
        "plans are deemed approved."
    ),
    (
        "If the Committee does not reject the plans within 30 days, the "
        "plans are deemed rejected."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "deemed approved within 90 days."
    ),
    (
        "The Committee must respond within 30 days. At the year's end the "
        "request is deemed denied."
    ),
    # From the review: 1 duty beside the result: does the body still have to act?.
    (
        "A request not answered in 30 days is deemed approved. The Board "
        "must vote on it."
    ),
    (
        "A request not answered in 30 days is deemed approved. The Board "
        "must decide on it."
    ),
    (
        "A request not answered in 30 days is deemed approved. The Board "
        "must approve or deny it."
    ),
    (
        "A request not answered in 30 days is deemed approved. The Board "
        "shall review it."
    ),
    (
        "A request not answered in 30 days is deemed approved. The Board "
        "will review the request."
    ),
    (
        "A request not answered in 30 days is deemed approved. The Board "
        "shall make a final decision."
    ),
    (
        "A request not answered in 30 days is deemed approved. The Board "
        "must give the owner a written decision."
    ),
    (
        "A request not answered in 30 days is deemed approved. The Board "
        "must rule on it at its next meeting."
    ),
    (
        "A request not answered in 30 days is deemed approved. The "
        "Committee shall decide at its next meeting."
    ),
    (
        "A request not answered in 30 days is deemed approved. The "
        "Committee shall decide by the end of the year."
    ),
    (
        "A request not answered in 30 days is deemed approved. The "
        "Committee must respond before the last day of the period."
    ),
    (
        "A request not answered in 30 days is deemed approved. The Board "
        "shall vote on the plans before the next annual meeting."
    ),
    (
        "A request not answered in 30 days is deemed approved. The "
        "Committee shall act on it promptly."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "deemed approved. The Board shall review it within 30 days."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "deemed approved. The Board must approve or deny the request "
        "within 30 days."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "deemed approved. The Board must decide within 30 days."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "deemed approved. The Board has 30 days to approve or deny it."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "deemed approved. The Board votes on it."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "deemed approved. The Board rules on it at its next meeting."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "deemed approved. The Board must vote on the plans."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "deemed denied. The Board must vote on the plans."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "deemed denied. The Board shall reconsider it."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "deemed denied. The Board shall review it within 30 days."
    ),
    (
        "If the manager does not respond within 30 days, the request is "
        "deemed denied. The Committee must decide on it."
    ),
    (
        "If the manager does not respond within 10 days, the request is "
        "deemed approved. The Committee shall consider the plans."
    ),
    (
        "If the manager does not respond within 10 days, the request is "
        "deemed approved. The Board must approve or deny the plans after "
        "10 days."
    ),
    (
        "The Board must vote on each request. If the Committee does not "
        "respond within 30 days, the request is deemed approved."
    ),
    (
        "The Board shall approve or deny every request. If the manager "
        "does not respond within 30 days, the request is deemed approved."
    ),
    (
        "The Board decides at its next meeting. If the Committee does not "
        "respond within 30 days, the request is deemed approved."
    ),
    # From the review: 2 the committee's own request.
    (
        "If its request is not answered within 10 days, the application is "
        "deemed denied."
    ),
    (
        "If its written request is not answered within 10 days, the "
        "application is denied."
    ),
    (
        "If a request is not answered within 10 days after the Committee "
        "sends it, the application is deemed denied."
    ),
    (
        "If the request is not answered within 10 days after the Committee "
        "made it, the application is deemed denied."
    ),
    (
        "If a written request is not answered within 10 days after it is "
        "sent by the Committee, the application is deemed denied."
    ),
    (
        "If the request is not answered within 10 days after it was made "
        "by the Committee, the application is deemed denied."
    ),
    (
        "If the Committee's request is not answered within 10 days, the "
        "application is deemed denied."
    ),
    (
        "If the Committee's requests are not answered within 10 days, the "
        "application is deemed denied."
    ),
    (
        "If such request is not answered within 10 days, the application "
        "is deemed denied."
    ),
    ("If that request is not answered within 10 days, the plans are deemed denied."),
    (
        "If a request to the owner is not answered within 10 days, the "
        "application is denied."
    ),
    ("A request of the Committee not answered within 10 days is deemed denied."),
    (
        "If a written request is not answered within 10 days, the "
        "application is deemed denied."
    ),
    ("If its requests are not answered in time, the application is denied."),
    ("If the request goes unanswered for 10 days, the application is denied."),
    ("If its request goes unanswered for 10 days, the application is denied."),
    (
        "If its request remains unanswered after 10 days, the application "
        "is deemed denied."
    ),
    (
        "If no answer is given to its request within 10 days, the "
        "application is deemed denied."
    ),
    # From the review: 3 whose reply, after a duty.
    (
        "The Committee shall send the owner a written response within 10 "
        "days. If no reply is received within 10 days, the request is "
        "deemed denied."
    ),
    (
        "The Committee shall notify the owner of its decision within 10 "
        "days. If no response is received within 10 days, the request is "
        "deemed denied."
    ),
    (
        "The Committee shall answer the owner within 10 days. If there is "
        "no reply within 10 days, the request is deemed denied."
    ),
    (
        "The Committee shall respond to the owner in writing within 10 "
        "days. If no answer comes within 10 days, the request is deemed "
        "denied."
    ),
    (
        "The Committee shall respond to the owner within 10 days. If it is "
        "not answered within 10 days, the request is deemed denied."
    ),
    (
        "The Committee must respond to the owner within 10 days. Failure "
        "to respond within 10 days is deemed a denial."
    ),
    (
        "The Committee must respond to the owner within 10 days. Failure "
        "to reply is deemed consent."
    ),
    (
        "The Committee will send the owner a response within 10 days. "
        "Without a reply within 10 days the request is deemed denied."
    ),
    (
        "The Committee will give the owner an answer within 10 days, and "
        "if no reply is received within 10 days, the request is deemed "
        "denied."
    ),
    (
        "The Board shall give the owner its decision within 10 days. If no "
        "written objection is received within 10 days, the request is "
        "deemed approved."
    ),
    (
        "The Committee shall mail the owner a decision within 10 days. If "
        "no response is received within 10 days after it is sent by the "
        "Committee, the request is deemed denied."
    ),
    (
        "The Committee shall review the request within 10 days. If no "
        "response is received within 10 days, the request is deemed denied."
    ),
    (
        "If no response is received within 10 days after the Committee "
        "sends the request, the application is deemed denied."
    ),
    (
        "After the Committee sends the plans, if no response is received "
        "within 10 days, the request is deemed denied."
    ),
    ("If no reply to the Committee is received within 10 days, the request is denied."),
    ("If no response is sent to the Committee within 10 days, the request is denied."),
    ("If the Board is sent no reply within 10 days, the request is denied."),
    (
        "If no reply is delivered to the Committee within 10 days, the "
        "request is denied."
    ),
    ("If no answer is made by the owner within 10 days, the request is denied."),
    (
        "If a reply from the owner is not received by the Board within 10 "
        "days, the request is denied."
    ),
    "If the owner has no reply within 10 days, the request is denied.",
    (
        "If the owner has no reply for the Committee within 10 days, the "
        "request is denied."
    ),
    (
        "If the owner gives the Committee no reply within 10 days, the "
        "request is denied."
    ),
    (
        "If no answer from the neighbors is received by the Committee "
        "within 10 days, the plans are deemed approved."
    ),
    (
        "If the Committee has no answer from the owner within 10 days, the "
        "request is deemed denied."
    ),
    ("If the Committee has no reply within 10 days, the request is deemed denied."),
    ("If the Committee is not answered within 10 days, the request is deemed denied."),
    (
        "If the Committee is given no reply within 10 days, the request is "
        "deemed denied."
    ),
    ("If the owner's failure to respond lasts 10 days, the request is deemed denied."),
    ("The failure of the owner to respond within 10 days is deemed a denial."),
    "The owner's silence for 10 days is deemed a denial.",
    "The silence of the neighbors for 10 days is deemed approval.",
    (
        "Failure of a member of the Committee to respond within 10 days is "
        "deemed approval."
    ),
    (
        "If one member of the Committee does not respond within 10 days, "
        "the request is deemed approved."
    ),
    (
        "If any reviewer does not respond within 10 days, the request is "
        "deemed approved."
    ),
    # From the review: 4 another matter, alone.
    ("If the improvement is not reviewed within 30 days, it is deemed approved."),
    (
        "If the improvements are not reviewed by the Committee within 60 "
        "days, they are deemed approved."
    ),
    (
        "If the finished improvement is not reviewed within 60 days, it is "
        "deemed approved."
    ),
    (
        "If the completed improvement is not reviewed by the Committee "
        "within 60 days, it is deemed approved."
    ),
    (
        "If the completed project is not reviewed by the Committee within "
        "60 days, it is deemed approved."
    ),
    (
        "If the Committee does not respond within 60 days after the "
        "improvement is completed, it is deemed approved."
    ),
    (
        "If the completed improvements are not disapproved by the "
        "Committee within 60 days, they are deemed approved."
    ),
    (
        "If the Board does not respond to the records request within 10 "
        "days, the request is deemed denied."
    ),
    (
        "If the Board does not respond to a request for records within 10 "
        "days, the request is deemed denied."
    ),
    (
        "If the Board does not respond to a hearing request within 10 "
        "days, the request is deemed denied."
    ),
    (
        "If the Board does not respond to the lease application within 10 "
        "days, the application is deemed approved."
    ),
    (
        "If the Board does not respond to a membership application within "
        "10 days, it is deemed approved."
    ),
    # From the review: 5 limits inside or near.
    "A complete request not answered within 30 days is deemed approved.",
    (
        "A properly completed application not answered within 30 days is "
        "deemed approved."
    ),
    "A paint request not answered within 30 days is deemed approved.",
    ("A landscaping request not answered within 30 days is deemed approved."),
    "A minor request not answered within 30 days is deemed approved.",
    "A second request not answered within 30 days is deemed approved.",
    "A repeated request not answered within 30 days is deemed approved.",
    "A renewed request not answered within 30 days is deemed approved.",
    "A later request not answered within 30 days is deemed approved.",
    ("A resubmitted request not answered within 30 days is deemed approved."),
    "A request not answered within 30 days is deemed approved in part.",
    ("A request not answered within 30 days is deemed approved for one year."),
    "A request not answered within 30 days is deemed approved for now.",
    "A request not answered within 30 days is deemed approved by June.",
    ("A request not answered within 30 days is deemed approved by Exception."),
    "A request not answered within 30 days is deemed approved by Hale.",
    ("A request not answered within 30 days shall be approved by the Board."),
    ("A request not answered within 30 days will be granted by the manager."),
    ("A request not answered within 30 days is regarded as approval of the Board."),
    (
        "A request not answered in 30 business days is deemed approved. "
        "The Committee shall answer in 30 days."
    ),
    (
        "A request not answered in one month is deemed approved. The "
        "Committee shall answer in 45 days."
    ),
    (
        "A request not answered in time is deemed approved. The Committee "
        "shall answer in 45 days."
    ),
    (
        "A request not answered in time is deemed approved. The Committee "
        "shall answer in a timely manner."
    ),
    (
        "A request not answered in 30 days is deemed approved. The "
        "neighbor may ask the Board to review the result."
    ),
    (
        "A request not answered in 30 days is deemed approved. It is "
        "approved by the Board."
    ),
    (
        "A request not answered in 30 days is deemed approved. It is "
        "deemed approved for a fee of $50."
    ),
    (
        "A request not answered in 30 days is deemed approved. The change "
        "is granted under Section 9."
    ),
    # From the review: 6 leaning and time.
    (
        "The Committee must answer a request at its next meeting. "
        "Otherwise it is denied."
    ),
    (
        "The Committee must answer a request in time. Otherwise it is "
        "deemed approved by the Board."
    ),
    ("The Committee must take action within 30 days. Otherwise the request is denied."),
    (
        "The Committee must notify the owner of its denial within 30 days. "
        "Otherwise the request is deemed approved."
    ),
    (
        "The Board must get back to the owner within 30 days. Otherwise "
        "the request is deemed denied."
    ),
    (
        "The Board must give the owner its response in time. If it does "
        "not, it is deemed denied."
    ),
    (
        "The Committee must answer within 30 days. If the Board does not, "
        "the request is deemed denied."
    ),
    (
        "The Committee must answer within 30 days. If the Board takes "
        "longer than 30 days, the request is approved."
    ),
    (
        "The Committee must answer a request after 30 days. Otherwise it "
        "is deemed denied."
    ),
    # .
    (
        "A request not answered within 45 days is deemed refused. The ARC "
        "shall give its decision within 60 days."
    ),
    (
        "A plan the Board does not act on within 20 days is deemed "
        "approved. The Board will decide on it within 40 days."
    ),
    (
        "An application not decided within 60 days is deemed denied. The "
        "Association must still answer it within 90 days."
    ),
    (
        "If the Board fails to act within 20 days, the plan is deemed "
        "approved. The Board shall act on it within 20 days."
    ),
    (
        "If the ARC does not reply within 15 days, the application is "
        "deemed denied. The Board must reply within 15 days."
    ),
    (
        "A request not answered in time is deemed denied. The manager must "
        "answer in time."
    ),
    (
        "Silence of the Committee for 30 days is deemed approval. The "
        "Committee must decide within 30 days."
    ),
    (
        "If the Board does not answer within 30 days, the request is "
        "deemed approved. The request shall be answered by the Board "
        "within 30 days."
    ),
    (
        "The manager must respond within 15 days. If the Board does not "
        "respond within 15 days, the plans are deemed approved."
    ),
    (
        "The Board shall act within 60 days. If the Association does not "
        "act within 60 days, the application is deemed denied."
    ),
    (
        "The Committee shall respond promptly. If the Committee does not "
        "respond within 30 days, the request is deemed approved."
    ),
    (
        "The Board shall decide at its next regular meeting. If the Board "
        "does not decide within 60 days, the request is deemed denied."
    ),
    (
        "The Committee must answer before the end of the quarter. If the "
        "Committee does not answer within 30 days, the plans are deemed "
        "approved."
    ),
    (
        "The Board must decide by the year's end. Otherwise the "
        "application is deemed denied."
    ),
    (
        "The ARC shall respond within a reasonable time. Otherwise the "
        "request is deemed approved."
    ),
    (
        "The Board must decide within two meetings. If it does not, the "
        "plan is deemed denied."
    ),
    (
        "The ARC must answer within 30 days. If the Board fails to, the "
        "request is deemed approved."
    ),
    (
        "The Committee must answer within 30 days, and a request the Board "
        "does not answer within 30 days is deemed denied."
    ),
    (
        "The Committee must answer at its next meeting, and a request not "
        "answered in time is deemed approved."
    ),
    # .
    ("If its request is left unanswered for 14 days, the plans are deemed refused."),
    (
        "If their request is not answered within 14 days, the application "
        "is deemed denied."
    ),
    ("If its application is not answered within 14 days, it is deemed denied."),
    "If its proposal gets no answer in 14 days, the plan is refused.",
    (
        "If a request is not answered within 7 days after the Board makes "
        "it, the request is deemed denied."
    ),
    (
        "If the request is not answered within 7 days after the manager "
        "has sent it, it is deemed denied."
    ),
    (
        "If a request is not answered within 7 days after it is made by "
        "the manager, it is deemed denied."
    ),
    (
        "If the request is not answered within 7 days of its submission by "
        "the Board, it is deemed denied."
    ),
    (
        "If a request is not answered within 7 days of the request of the "
        "Board, it is deemed denied."
    ),
    ("A request not answered within 7 days after the ARC sent it is deemed denied."),
    (
        "A request not answered within 7 days after it was delivered by "
        "the ARC is deemed denied."
    ),
    ("If the request is not answered within 14 days, the plans are deemed refused."),
    ("If a proposal is not answered within 14 days, the application is deemed denied."),
    (
        "If the request remains unanswered for 14 days, the plans and "
        "specifications are refused."
    ),
    ("Should any request go unanswered for 14 days, the application is denied."),
    (
        "If the change request is not answered within 14 days, the change "
        "is deemed refused."
    ),
    # .
    (
        "The Board must reply to the owner within 20 days. If no answer is "
        "given within 20 days, the application is deemed denied."
    ),
    (
        "The ARC shall answer within 20 days. In the absence of a reply "
        "within 20 days, the plans are deemed approved."
    ),
    ("The Board shall decide within 20 days. Silence for 20 days is deemed approval."),
    (
        "The Board shall decide within 20 days. Lack of a response within "
        "20 days is deemed denial."
    ),
    ("The ARC must reply within 20 days. No response within 20 days means approval."),
    (
        "The ARC must reply within 20 days. Failure to answer within 20 "
        "days constitutes approval."
    ),
    (
        "The Board must reply to the owner within 20 days. Unless a reply "
        "is given within 20 days, the request is deemed denied."
    ),
    (
        "The Board must reply to the owner within 20 days. If a reply is "
        "not received within 20 days, the request is deemed denied."
    ),
    (
        "The Board must reply to the owner within 20 days. If neither "
        "approval nor denial is given within 20 days, the request is "
        "deemed denied."
    ),
    (
        "The Board must reply to the owner within 20 days, and if there is "
        "no reply within 20 days, the request is deemed denied."
    ),
    (
        "The Board must reply to the owner within 20 days. If the deadline "
        "is missed, the request is deemed denied."
    ),
    (
        "The Board must reply to the owner within 20 days. If nobody "
        "answers within 20 days, the request is deemed approved."
    ),
    (
        "The Board must reply to the owner within 20 days. If it is not "
        "answered, the request is deemed denied."
    ),
    # .
    (
        "If the Board does not act on the completed project within 30 "
        "days, the project is deemed approved."
    ),
    (
        "If the ARC does not reject the completed change within 30 days, "
        "it is deemed approved."
    ),
    (
        "If the completed alterations are not reviewed by the Board within "
        "30 days, they are deemed approved."
    ),
    (
        "If the completed modification is not disapproved within 45 days, "
        "it is deemed approved."
    ),
    (
        "If the ARC does not disapprove the improvement within 45 days, it "
        "is deemed approved."
    ),
    (
        "If the Board does not respond within 45 days, the improvements "
        "are deemed approved."
    ),
    ("An improvement not rejected by the ARC within 45 days is deemed approved."),
    (
        "The Board must review the improvement within 45 days. Otherwise "
        "it is deemed approved."
    ),
    (
        "If the Committee does not act on the exterior improvement within "
        "45 days, it is deemed approved."
    ),
    (
        "Improvements that the Committee has not rejected within 30 days "
        "are deemed approved."
    ),
    ("A completed application not answered within 30 days is deemed denied."),
    (
        "If the Board does not act on a complete application within 30 "
        "days, the application is deemed approved."
    ),
    (
        "If the ARC does not answer a full application within 30 days, the "
        "application is deemed approved."
    ),
    (
        "The Board must answer a complete request within 30 days. "
        "Otherwise the request is deemed approved."
    ),
    (
        "If the Board does not respond within 30 days, the complete "
        "application is deemed approved."
    ),
    (
        "A properly completed request the Committee fails to answer in "
        "time is deemed approved."
    ),
    ("A request not answered within 30 days is deemed approved by Variance."),
    ("A request not answered within 30 days is deemed approved by Special Exception."),
    ("A request not answered within 30 days is deemed denied by Default Rule."),
    # From the review: A last look: an owner's receipt, an owner's request, and two bodies.
    (
        "The Committee must answer within 30 days. The Board must answer "
        "within 30 days. A request not answered in 30 days is deemed "
        "approved."
    ),
    (
        "The Committee must answer within 30 days. The Board must decide "
        "within 30 days. A request not answered in time is deemed denied."
    ),
    (
        "The Board must decide within 30 days. The Committee must answer "
        "within 30 days. If it does not respond within 30 days, the "
        "request is deemed approved."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "deemed approved. If the Board does not respond within 30 days, "
        "the request is deemed approved."
    ),
    (
        "If the Committee does not respond within 30 days, the request is "
        "deemed approved. It is deemed approved by the Board."
    ),
    (
        "If a written request is not answered within 10 days, the owner's "
        "request is deemed denied."
    ),
    (
        "If a written request is not answered within 10 days, the "
        "applicant's request is denied."
    ),
    ("If a request is not answered within 10 days, the owner's request is denied."),
    (
        "If the request is not answered within 10 days after the owner "
        "receives it, the request is denied."
    ),
    (
        "If a written request is not answered within 10 days after the "
        "owner receives it, it is deemed denied."
    ),
    (
        "A request not answered within 10 days after the owner receives it "
        "is deemed denied."
    ),
    (
        "A request not answered within 10 days after the applicant "
        "receives it is deemed denied."
    ),
    (
        "A request not answered within 10 days after the owner has "
        "received it is deemed denied."
    ),
    (
        "If the Committee does not respond within 10 days after the owner "
        "receives the request, the request is denied."
    ),
    (
        "If the Committee does not respond within 10 days after the owner "
        "receives the plans, the request is denied."
    ),
    (
        "The Committee must answer in 10 days. If a request is not "
        "answered within 10 days after the owner receives it, it is denied."
    ),
    (
        "If such request is not answered within 10 days, the owner's "
        "request is deemed denied."
    ),
    (
        "If the plans are not answered within 10 days, the owner's plans "
        "are deemed denied."
    ),
    # .
    (
        "If the request is not answered within 14 days after the applicant "
        "has received it, the request is deemed refused."
    ),
    (
        "A proposal not answered within 14 days from the date the "
        "homeowner receives it is deemed denied."
    ),
    (
        "If a written request is not answered within 20 days after you "
        "receive it, the request is deemed denied."
    ),
    (
        "If the plans are not answered within 7 days after the lot owner "
        "received them, the plans are deemed refused."
    ),
    (
        "A request left unanswered for 30 days after each owner receives "
        "it is deemed approved."
    ),
    (
        "The request is deemed denied if it is not answered within 10 days "
        "after the member receives the request."
    ),
    (
        "If the Board does not act within 15 days since the unit owner "
        "received the application, the application is deemed denied."
    ),
    # .
    (
        "If a proposal is not answered within 14 days, the applicant's "
        "proposal is deemed refused."
    ),
    ("If the request goes unanswered for 21 days, your request is deemed denied."),
    (
        "If any application remains unanswered after 30 days, the "
        "homeowner's application is deemed denied."
    ),
    (
        "The owner's request is deemed denied if a request is not answered "
        "within 10 days."
    ),
    "If this request is not answered in time, his request is denied.",
    (
        "If a written plan is not approved or denied within 30 days, the "
        "lot owner's plan is deemed denied."
    ),
    ("Should a request go unanswered for 14 days, any owner's request is denied."),
    (
        "If the request is not answered within 10 days, her written "
        "request is deemed refused."
    ),
    # .
)

# The review's sentences, and some beside the ones above, that do say a side.
SAYS_A_SIDE = (
    (
        (
            "If no written objection is made to the request by the Committee "
            "within 10 days, the request is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "If the Committee has not approved the plans in writing within 30 "
            "days, they are deemed denied."
        ),
        "denied",
    ),
    ("If the request is pending after 30 days, it is denied.", "denied"),
    (
        (
            "If the Committee does not give the owner a written answer within "
            "30 days, the request is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "If the Committee does not decide in writing within 30 days, the "
            "request is deemed approved."
        ),
        "approved",
    ),
    (
        ("If the Committee does not vote within 30 days, the request is denied."),
        "denied",
    ),
    (
        ("If the Committee does not review the request within 30 days, it is denied."),
        "denied",
    ),
    (
        (
            "A late request is denied. If the Committee does not respond "
            "within 30 days, the request is deemed denied."
        ),
        "denied",
    ),
    (
        (
            "If the Committee does not give a final decision within 30 days, "
            "the request is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "The request is deemed approved unless the Committee responds "
            "within 30 days."
        ),
        "approved",
    ),
    (
        ("The request is deemed denied unless the Committee responds within 30 days."),
        "denied",
    ),
    (
        (
            "The request is deemed approved unless acted on by the Committee "
            "within 30 days."
        ),
        "approved",
    ),
    ("The request is deemed approved if not denied within 30 days.", "approved"),
    (
        ("If the Committee does not respond within 30 days, the owner has approval."),
        "approved",
    ),
    (
        (
            "If the Committee does not respond within 30 days, the owner has "
            "the consent of the Board."
        ),
        "approved",
    ),
    (
        (
            "If the Committee does not respond within 30 days, the request is "
            "approved by default."
        ),
        "approved",
    ),
    (
        (
            "If the Committee does not respond within 30 days, the request "
            "shall be deemed approved under Section 9."
        ),
        "approved",
    ),
    (
        (
            "If the Committee does not respond within 30 days, the refusal is "
            "deemed given."
        ),
        "denied",
    ),
    (
        (
            "If the Committee does not respond within 30 days, approval is "
            "deemed refused."
        ),
        "denied",
    ),
    (
        (
            "If the Committee does not respond within 30 days, the disapproval "
            "is implied."
        ),
        "denied",
    ),
    (
        ("If the Committee does not respond within 30 days, that means approval."),
        "approved",
    ),
    ("If the Committee does not respond within 30 days, it is denied.", "denied"),
    (
        (
            "If the Committee does not respond within 30 days, it is deemed to "
            "have denied the request."
        ),
        "denied",
    ),
    (
        (
            "If the Committee does not respond within 30 days, its denial is "
            "deemed issued."
        ),
        "denied",
    ),
    (
        (
            "If the Committee does not respond in writing within 30 days, the "
            "request is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "If the Committee does not respond within 30 days after the owner "
            "submits it to the Board, it is denied."
        ),
        "denied",
    ),
    (
        (
            "The Committee shall not take longer than 30 days, and a request "
            "not answered in time is deemed approved."
        ),
        "approved",
    ),
    ("However, a request not answered in time is deemed approved.", "approved"),
    (
        (
            "Notwithstanding the foregoing, a request not answered in time is "
            "deemed approved."
        ),
        "approved",
    ),
    ("The owner may treat the silence of the Committee as approval.", "approved"),
    ("No decision by the Board means denial.", "denied"),
    (
        (
            "If the applicant's request is not answered within 10 days, it is "
            "deemed denied."
        ),
        "denied",
    ),
    (
        (
            "If a reviewer does not respond within 10 days, the plans are "
            "deemed approved."
        ),
        "approved",
    ),
    (
        (
            "If the manager does not respond within 10 days, the request is "
            "deemed approved."
        ),
        "approved",
    ),
    (
        (
            "If the Developer does not respond within 10 days, the request is "
            "deemed denied."
        ),
        "denied",
    ),
    (
        (
            "If the managing agent does not send the owner a reply within 10 "
            "days, the request is deemed denied."
        ),
        "denied",
    ),
    ("A filed request not answered within 30 days is deemed approved.", "approved"),
    ("A design request not answered within 30 days is deemed approved.", "approved"),
    (
        ("Under Section 9, a request not answered within 30 days is deemed approved."),
        "approved",
    ),
    (
        ("A request not answered within 30 days is deemed approved under Section 9."),
        "approved",
    ),
    (
        (
            "A request not answered within 30 days is deemed approved as "
            "provided in Section 9."
        ),
        "approved",
    ),
    (
        (
            "A request not answered within 30 days is deemed approved with its "
            "conditions, if any."
        ),
        "approved",
    ),
    (
        ("A request not answered within 30 days is deemed approved by the Board."),
        "approved",
    ),
    (
        (
            "A request not answered within 30 days is deemed approved by the "
            "Committee and the Board."
        ),
        "approved",
    ),
    ("A request not answered within 30 days shall then be approved.", "approved"),
    ("A request not answered within 30 days shall be approved.", "approved"),
    ("A request not answered within 30 days is to be approved.", "approved"),
    ("A request not answered within 30 days is presumed approved.", "approved"),
    ("A request not answered within 30 days is assumed approved.", "approved"),
    ("A request not answered within 30 days means approval.", "approved"),
    (
        (
            "A request not answered in 30 days is deemed approved. Any "
            "approval expires if work is not begun within 30 days."
        ),
        "approved",
    ),
    (
        (
            "A request not answered in 30 days is deemed approved. An approval "
            "is void if work has not been started by the end of the year."
        ),
        "approved",
    ),
    (
        (
            "A request not answered in 30 days is deemed approved. The "
            "approval lapses if work is not completed on time."
        ),
        "approved",
    ),
    (
        (
            "A request not answered in 30 days is deemed approved. Work begun "
            "without approval must be stopped."
        ),
        "approved",
    ),
    (
        (
            "A request not answered in 30 days is deemed approved. A request "
            "is complete when the Committee has every plan and sample it asked "
            "for."
        ),
        "approved",
    ),
    (
        (
            "A request is complete when the Board has the plans and sample it "
            "asked for. If the Committee does not respond within 30 days, the "
            "request is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "A request not answered in 30 days is deemed approved. The owner "
            "may ask the Board to review the result."
        ),
        "approved",
    ),
    (
        (
            "A request not answered in 30 days is deemed approved. A late "
            "request is approved."
        ),
        "approved",
    ),
    (
        (
            "A request not answered in 30 days is deemed denied. The Committee "
            "may later approve it."
        ),
        "denied",
    ),
    (
        (
            "A request not answered in 30 days is deemed denied. The Board may "
            "later approve it."
        ),
        "denied",
    ),
    (
        (
            "A request not answered in 30 days is deemed denied. A request "
            "needs the written approval of the Board."
        ),
        "denied",
    ),
    (
        (
            "A request not answered in 30 days is deemed denied. No fence "
            "shall be built until the request is approved."
        ),
        "denied",
    ),
    (
        (
            "The Committee must respond within 30 days. If the Committee takes "
            "longer, the request is approved."
        ),
        "approved",
    ),
    (
        (
            "The Board must answer a request within 30 days. Thereafter it is "
            "deemed denied."
        ),
        "denied",
    ),
    (
        (
            "The Committee must answer a request within 30 days. If 30 days "
            "pass, it is deemed approved."
        ),
        "approved",
    ),
    (
        ("The Committee must review a request within 30 days. Otherwise it is denied."),
        "denied",
    ),
    (
        (
            "The Committee must notify the owner of its decision within 30 "
            "days. Otherwise the request is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "The Committee shall give its decision within 30 days. Otherwise "
            "the request is deemed denied."
        ),
        "denied",
    ),
    (
        (
            "A decision shall be given by the Committee within 30 days. "
            "Otherwise the request is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "Each request shall be answered by the Committee within 30 days. "
            "After that period the request is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "The owner shall have a reply from the Committee within 30 days. "
            "Otherwise the request is deemed denied."
        ),
        "denied",
    ),
    (
        (
            "If no response is received from the Committee within 30 days, the "
            "request is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "If no decision is made by the Board within 60 days, the request "
            "is deemed denied."
        ),
        "denied",
    ),
    (
        (
            "The Committee shall respond within thirty (30) days. If the "
            "Committee does not respond within 30 days, the request is deemed "
            "approved."
        ),
        "approved",
    ),
    (
        (
            "A request not answered within 30 days is deemed denied. The Board "
            "may later approve it."
        ),
        "denied",
    ),
    (
        (
            "A request not answered within 30 days is deemed denied. No fence "
            "shall be built without the written approval of the Committee."
        ),
        "denied",
    ),
    (
        (
            "A request not answered within 30 days is deemed approved. An "
            "approval lapses if work has not begun within 120 days."
        ),
        "approved",
    ),
    (
        (
            "If no written objection is received from the Committee within 15 "
            "days, the plans are deemed approved."
        ),
        "approved",
    ),
    (
        (
            "The Committee must answer within 30 days. If it does not respond "
            "within 30 days, the request is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "The Board shall decide within 60 days. If the Board does not "
            "decide within 60 days, the plans are deemed denied."
        ),
        "denied",
    ),
    (
        (
            "The Committee must answer in time. A request not answered in time "
            "is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "The ARC shall answer each request within 45 days. If the ARC "
            "fails to answer within 45 days, the request is deemed denied."
        ),
        "denied",
    ),
    (
        (
            "If the Committee does not act within 30 days after it receives "
            "the request, the request is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "If the Board does not respond within 30 days after submission of "
            "the plans to the Board, the plans are deemed denied."
        ),
        "denied",
    ),
    (
        (
            "If the Committee does not respond within 30 days of receipt of a "
            "complete application, the application is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "If the request is not answered within 30 days after the owner "
            "submits it, the request is deemed denied."
        ),
        "denied",
    ),
    ("A request not answered in time is deemed approved by Hale Inc.", "approved"),
    (
        (
            "If the Committee does not act on the plans within 30 days, the "
            "request is deemed denied."
        ),
        "denied",
    ),
    (
        (
            "If the owner's request is not answered within 10 days, the "
            "request is denied."
        ),
        "denied",
    ),
    (
        (
            "If the applicant's request is not answered within 10 days, the "
            "applicant's request is deemed denied."
        ),
        "denied",
    ),
    (
        (
            "If the Committee does not answer a request within 10 days, the "
            "owner's request is deemed denied."
        ),
        "denied",
    ),
    (
        (
            "If the request is not answered within 30 days after it is "
            "received, the request is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "If the Committee does not respond within 30 days after the owner "
            "sends the request, the request is deemed approved."
        ),
        "approved",
    ),
    (
        (
            "A request not answered within 10 days after the Committee "
            "receives it is deemed denied."
        ),
        "denied",
    ),
)

DUTY = "The Committee must answer within 30 days."
OTHERWISE = "Otherwise the request is deemed denied."
AFTER_THAT = "After that the request is deemed denied."


@pytest.mark.parametrize("sentence", SAYS_NOTHING)
def test_what_is_not_the_bodys_own_silence_says_nothing(sentence: str) -> None:
    """protects=no owner is told that silence approves, or denies, by the
    silence of somebody else, on another matter, or under a limit;
    fails_when=one of them is read as approved or as denied;
    no_claim=a few are true, and a limit in another section is not seen.
    """
    assert silence_meaning_in(sentence, sentence) == "other"


@pytest.mark.parametrize(("sentence", "means"), SAYS_A_SIDE)
def test_the_bodys_own_silence_keeps_its_side(sentence: str, means: str) -> None:
    """protects=the stricter rule still reads what is plainly said of the
    body's own silence, and reads it the right way round;
    fails_when=one of them is lowered to `other`, or read as the other side;
    no_claim=many a true sentence is lost.
    """
    assert silence_meaning_in(sentence, sentence) == means


@pytest.mark.parametrize(
    ("quotation", "section", "means"),
    [
        (OTHERWISE, f"{DUTY} {OTHERWISE}", "denied"),
        (AFTER_THAT, f"{DUTY} {AFTER_THAT}", "denied"),
        (OTHERWISE, f"The owner must answer within 30 days. {OTHERWISE}", "other"),
        (
            OTHERWISE,
            f"{DUTY} {OTHERWISE} The owner must answer within 10 days. {OTHERWISE}",
            "other",
        ),
        (
            OTHERWISE,
            (
                "The Committee may ask the owner to explain. A reply is due within "
                f"10 days. {OTHERWISE}"
            ),
            "other",
        ),
        (OTHERWISE, f"1. {DUTY} 2. {OTHERWISE}", "other"),
        (OTHERWISE, f"{DUTY} The owner pays. {OTHERWISE}", "other"),
        (OTHERWISE, f"{OTHERWISE} {DUTY}", "other"),
        (
            f"The owner pays. {OTHERWISE}",
            f"{DUTY} The owner pays. {OTHERWISE}",
            "other",
        ),
        (
            OTHERWISE,
            f"The Board must decide on the budget within 30 days. {OTHERWISE}",
            "other",
        ),
        (OTHERWISE, f"The Board must vote within 30 days. {OTHERWISE}", "other"),
        (
            OTHERWISE,
            f"{DUTY} {OTHERWISE} {DUTY} Otherwise the request is deemed approved.",
            "other",
        ),
    ],
)
def test_a_leaning_sentence_needs_the_bodys_duty_before_it(
    quotation: str, section: str, means: str
) -> None:
    """protects="otherwise" is read with the duty of the body that stands right
    before it, and with nobody else's;
    fails_when=an owner's duty, or one that names nobody, is taken for it;
    no_claim=a duty in another section is not seen, and the sentence is lost.
    """
    assert silence_meaning_in(quotation, section) == means
