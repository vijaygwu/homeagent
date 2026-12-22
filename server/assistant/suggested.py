"""The six suggested questions of the owner's page, written once
(docs/specs/m4-3-homeowner-assistant.md, "The stand-in and the demo").

The page draws them from what the server sends, the stand-in for the
model answers them and nothing else, and the demo asks some of them. Each
says what the stand-in picks for it: a group of figures, or the first
sentence of the section under a heading that holds some words.

This module imports no model client.
"""

from dataclasses import dataclass

from agents.quoting import one_spaced


@dataclass(frozen=True)
class SuggestedQuestion:
    """One suggested question, with what answers it: `group`, or `heading`
    and `words`, and never both."""

    text: str
    # A name of `FIGURE_GROUPS`.
    group: str | None = None
    # A section's heading, as the documents have it, and the words, in
    # lower case, that the sentence to quote holds in any letter case.
    heading: str | None = None
    words: str | None = None


SUGGESTED_QUESTIONS: tuple[SuggestedQuestion, ...] = (
    SuggestedQuestion("How much do I owe?", group="balance"),
    SuggestedQuestion("Did you receive my last payment?", group="latest_payment"),
    SuggestedQuestion("How many pets may I keep?", heading="Pets", words="pets"),
    SuggestedQuestion(
        "How much is the late fee?", heading="Assessments: Late Fees", words="late fee"
    ),
    SuggestedQuestion(
        "Can I rent out my home for short stays?",
        heading="Use Restrictions: Short-Term Rentals",
        words="short-term rentals",
    ),
    SuggestedQuestion(
        "Who repairs my roof?", heading="Maintenance: Roofs", words="roofs"
    ),
)

# The six as the page is sent them, in its order.
SUGGESTED_TEXTS: tuple[str, ...] = tuple(
    question.text for question in SUGGESTED_QUESTIONS
)


def suggested(text: str) -> SuggestedQuestion | None:
    """The suggested question a text is, word for word once each run of
    white space is made one space; None for any other text."""
    asked = one_spaced(text)
    return next(
        (question for question in SUGGESTED_QUESTIONS if question.text == asked), None
    )
