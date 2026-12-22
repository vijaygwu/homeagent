# 0088: the builder's choices in architectural requests and the owner's home page

Date: 2026-12-22
Decided by: the builder of `docs/specs/m2-3-architectural-requests.md`, for what the spec left open. Each can be changed by the founder's session.

**The owner's home page**

1. **The three newest of a home's questions and requests are read from the first fifty of each list.** An owner of several homes who asked more than fifty things since can find a home's card short. No endpoint was added for it.
2. **A payment is green as well as in a column of its own**, so that it is told from a charge at a glance, and by its words for a reader who sees no colour.
3. **"Ask {company} how to pay" is a link to Ask a question.** The page takes no payment, and that is the one way to ask that the product has.
4. **The title on the card is one line, cut short where it is too long**, with its day and its state under it. At 390 pixels a title, a day and a pill do not fit on one line.
5. **The zeros at the front of a street's number are left off by the page.** They are the world's, and the stored street is as it was.
6. **A home with no account yet shows what the owner can go on to on the right**, where the activity would stand, so that the page is not half empty. A request that was sent again is left off the card: the later one stands for it.

**The owner's page of requests**

7. **While the form follows an earlier request it has a Cancel button**, which gives back what was typed before.
8. **After a refusal that the earlier request has changed, the form still follows it**, so that a second press cannot send a request with no link to it.
9. **A request put back by a correction shows both lines**: that the decision was recorded by mistake, and that the decision will be shown here.

**The staff's page**

10. **An empty list of what waits has the link "Show all requests"**, so that the page is not a dead end once everything is decided.
11. **"Record it" waits until the section's text was read.** What the owner will read holds the whole section, and a person confirms no less than that.
12. **A text that could not be stored stays on the page to copy**, under "What you typed was not saved. Copy it if you still need it."
13. **A request has no link from a recorded decision to its section on the documents page.** The section's own text opens in place instead.

**The gate**

14. **The browser file runs in the zone of UTC.** The server refuses a day earlier than the day before the request was sent, by its own date, and "Overdue" is of the reader's. In Los Angeles in the evening no day is both past for the reader and accepted by the server.
15. **`web/e2e/zz-*.spec.ts` may name the address `/portal/changes`**, since the owner's home they draw from made-up answers links to it. They send nothing.
