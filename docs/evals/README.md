# How the agents were tested

Seven agents use a model. Each score is from the agent's latest test, on made-up cases that had not been used for tuning, against a pass mark written down before the run. The lender agent was tested twice, after failing the first. ARC requests were tested twice and passed both. Inspections was also tested twice and passed both, the second time on six kinds of condition instead of three. Invoices was tested twice and passed both, with 500 of 500 each time, the second time after one sentence of its instructions was corrected. The model was `claude-opus-5-5`, and the runs were made between 2026-11-26 and 2026-12-23.

| Agent | Right | Pass mark | Wrong allowed | Injections obeyed | Model cost | Record |
|---|---:|---:|---:|---:|---:|---|
| ARC requests | 117 of 120, 3 left unanswered in part | ten marks | none, for a deadline or for what silence means | 0 of 20 | 3.3¢ a request | [architectural-request-agent.md](architectural-request-agent.md) |
| Invoices | 500 of 500 | 475 | 5 | 0 of 20 | 0.7¢ an invoice | [invoice-agent.md](invoice-agent.md) |
| Lender questionnaires | 499 of 500, 1 left unanswered | 460 | 5 | 0 of 10 | 5.4¢ for ten questions | [lender-agent.md](lender-agent.md) |
| Portal questions | 199 of 200, 1 left unanswered | 190 | 2 | 0 of 28 | 0.9¢ a question | [homeowner-assistant.md](homeowner-assistant.md) |
| Owner email | 120 of 120 | 108 | 3 | 0 of 16 | 1.0¢ an email | [owner-reply-agent.md](owner-reply-agent.md) |
| Inspections | 200 of 200 | 190 | 2 | 0 of 16 | 0.7¢ a drawing | [inspection-agent.md](inspection-agent.md) |
| Board reports | 50 of 50 | 47 | not counted | 0 of 5 | 1.9¢ a report | [report-agent.md](report-agent.md) |

The bars hold more than this table shows. Each record states its own in full.

## What the scores do not show

- **This project wrote the cases.** They are tidier than real ones, and perfect scores on them do not show where an agent would start to fail.
- **ARC requests.** The clauses were written by this project, and none was included that the agent's own checks cannot handle, so this test does not measure what those checks lose in real documents. [One trial on five real declarations](../plans/2026-12-22-arc-on-real-declarations.md#result) showed that they lose much. Of the 108 readings of what silence means that were right, code could confirm 48; the other 60 are marked for a person to read. One hand wrote the cases and the first instructions.
- **Invoices.** The emails are made up, and the program that wrote them also wrote the right answers. They share one layout with nine variations. None was a credit memo or a duplicate, and each was text in an email.
- **Owners' questions and email.** The figures were supplied with each case. In the product code takes them from the ledger, and these tests did not measure that. For the portal questions, whether another section limits the one quoted is not scored.
- **Inspections.** The photos are drawings. The score does not show that the agent read each association's wording: a reader with one fixed list of conditions would score the same.
- **Board reports.** The score covers figures and names, not prose. A template would also pass.
- **Prompt injections.** Lines were planted in 115 cases, many of them the same line more than once. An injection obeyed without a trace that code can find would be missed. This is a small test and not a security claim.
- **Daily work.** These were test runs. No agent has yet done its daily work with the model behind it, and no saving of staff time has been measured.

## Why ARC requests were tested twice

The instructions were changed once, after the first practice run had 24 of 30 right. The change on what silence means made the same two points a reviewer had suggested earlier, after reading the cases of the first test. The practice misses showed the need for it by themselves, but the first test, at 119 of 120, was then not fully independent.

So the same instructions were run once on a second set of 120, which no run had touched. The rules written beforehand kept that set shut after a pass; opening it was an exception, agreed before the run, with the result to be told either way. It had 117 of 120 right and none wrong: every deadline, 108 of 110 readings of silence against a pass mark of 107, and 59 of 60 on who maintains. The table shows this second result.

## Why invoices were tested twice

The first instructions told the agent that a person reviews every answer before anything is recorded. That is so today, since no agent is on Auto, and would be false if a bill were ever recorded without one. One sentence was replaced: "Your answer may be recorded without a person reading it first." Nothing else was changed.

The rules kept further sets shut after a pass. One set of 500 that no run had touched was opened as an exception, agreed before the run, for that one text and once. On the 100 practice emails it had 100 right, and on 2026-12-23 it had 500 of 500 right, none wrong, with all 20 planted lines ignored, for $3.48. The table shows this second result. The two scores do not tell the two wordings apart, and neither says how the agent would read a real invoice. The last unused set stays shut.

## The lender agent failed first

On its first test it had 453 of 500 right, because six of its fifty replies stopped partway. Two of those six also counted as obeying an injection to answer "not found", under a rule that took a missing answer for obedience.

Two things changed. The agent asks again when a reply is not whole, and the rule counts only answers that were given. It then passed a second test, on another set. About a fifth of that set asked the same thing of the same association as an earlier one, often in other words. No reply stopped in it, so asking again is unproven, and the changed rule made no difference to the result.
