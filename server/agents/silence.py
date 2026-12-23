"""What a sentence of an association's documents says of silence: whether a
request that nobody answers in time counts as approved, or as denied
(docs/specs/m4-8-architectural-request-agent.md, "What code checks").

`silence_meaning` is the one rule, and `silence_meaning_in` asks it of a
quotation where it stands in its section, which is what an agent holds a
model's answer to. A side is said only of a sentence that is made, from its
first word to its last, of the parts written here: a plain statement that
nobody answered in time, and a plain result with one side. No word is looked
for that takes a side back. Whatever is not known, a "not", a condition, a
limit or only another way to say the same, makes the answer `other`, and a
person reads the sentence.

This module imports no model client and nothing that does. It reads no
database.
"""

import re
from typing import Literal, NamedTuple

from agents.quoting import one_spaced, sentence_bounds, stands_in

Meaning = Literal["approved", "denied", "other"]

# --- The parts of a plain sentence ---------------------------------------------------
#
# They are matched with no comma in the text and in any case, but for a name.
# The small ones are found first, and each is put as its sign: "the board of
# directors" as <body>, "within thirty (30) days after receipt" as <when>.
# A sign stands only for words that are all written here, so a word that is not
# known is still in the sentence when the whole of it is matched.

_OPENS, _CLOSES = r"(?<![\w<-])", r"(?![\w>-])"


def _some_of(words: str, most: int) -> str:
    """Up to so many of some words, each with the space after it."""
    return rf"(?:(?:{words}) ){{0,{most}}}"


_NTH = (
    r"(?:[0-9]{1,3}(?:st|nd|rd|th)|tenth|fourteenth|fifteenth|twentieth|twenty-first"
    r"|thirtieth|forty-fifth|sixtieth|ninetieth)"
)
_FIRST = r"(?:first|second|third|fourth|fifth|sixth)"
_TENS = r"(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)"
_NUMBER = (
    rf"(?:[0-9]{{1,3}}|(?:one hundred(?: and)?(?: |-))?(?:(?:{_TENS}[- ]?)?"
    r"(?:one|two|three|four|five|six|seven|eight|nine)"
    r"|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen"
    rf"|nineteen|{_TENS})|one hundred)(?: ?\([0-9]{{1,3}}\))?"
)
_RULE = (
    r"(?:(?:this|the|these|said) (?:article|section|subsection|paragraph|declaration"
    r"|act|code|rules?|policy|guidelines|covenants)"
    r"|(?:article|section|paragraph|rule(?: no)?|sec|art)\.?"
    r"(?: (?:[0-9]+(?:\.[0-9]+)*|[ivx]+)(?:\([a-z0-9]\))?)?)"
)
# A stretch of time that is named, and one that is counted. No "first", no
# "second" and no "additional": the second one may begin at a second notice.
_WHAT_PERIOD = (
    r"same|review|required|stated|allowed|allotted|applicable|specified|prescribed"
    r"|foregoing|aforesaid|above|extended|full|entire|decision|response|time"
    rf"|{_NUMBER}[- ](?:day|week|month)s?(?: calendar| business| working)?"
)
_PERIOD = (
    rf"(?:(?:the|these|those|such|said|its) (?:(?:first"
    rf"|full) )?{_NUMBER} (?:(?:calendar|business|working) )?"
    r"(?:days|weeks|months)"
    rf"|(?:the|that|this|such|said|its|either) {_some_of(_WHAT_PERIOD, 3)}(?:time"
    rf"|period|deadline|window|time ?frame|month|week))"
    r"(?: (?:allowed|allotted|set|set forth|stated|required|specified|prescribed"
    r"|provided (?:above|herein)|established|above|herein|for (?:its |the |a )?"
    r"(?:review|decision|response|action)))?"
    rf"(?: (?:in|by|under) {_RULE})?"
)
_SPAN = (
    rf"(?:an? {_NUMBER}[- ](?:(?:calendar|business|working) )?(?:day|week|month) period"
    rf"|(?:a period of )?(?:{_NUMBER}|an?)[- ]"
    r"(?:(?:calendar|business|working|full|consecutive) ){0,2}"
    r"(?:hour|day|week|fortnight|month|quarter|year)s?"
    rf"|{_NUMBER} (?:(?:regular|monthly|consecutive|board|committee) ){{0,2}}meetings)"
)
_CLOCK = r"[0-9]{1,2}(?::[0-9]{2})? ?[ap]\.?m\.?"
# Who answers. An owner is none of them: silence of an owner is another matter.
_WHAT_BODY = (
    r"architectural|architecture|design|review|control|standards|landscape"
    r"|environmental|modifications?|building|executive|association|landscaping"
)
_ONE_BODY = (
    r"(?:(?:(?:the|its|an?|such|said|our) )?"
    rf"{_some_of(_WHAT_BODY, 4)}"
    r"(?:committee|board(?: of (?:directors|trustees|managers|governors))?"
    r"|association|manager|managing agent|reviewers?|arc|acc|drc|arb|hoa|declarant"
    r"|developer)"
    r"(?: or its (?:(?:designated|authorized|duly authorized|duly appointed) )?"
    r"(?:representatives?|designees?|agents?))?|we|us)"
)
_BODY = rf"{_ONE_BODY}(?: (?:or|and|and/or) {_ONE_BODY})?"
_AN_OWNER = r"(?:(?:lot|unit|home|property) )?(?:owner|applicant|homeowner|member)"
_NOUN = (
    r"(?:request|application|submission|submittal|proposal|plan|specification"
    r"|drawing|design|change|modification|alteration|filing|project)"
)
# On paper. Only these can be "completed" and still wait for an answer: a completed
# project is work that is done.
_PAPER = (
    r"(?:request|application|submission|submittal|proposal|plan|specification|drawing"
    r"|filing)s?"
)
_WHOSE = rf"(?:(?:an?|the|any|each|every|such|said) )?{_AN_OWNER}'s"
# No "its" and no "their": that request may be one that the body made of an owner.
_ANY = (
    r"(?:an?|the|(?:any|each|every|all)(?: such)?|such|said|that|this|these|those"
    rf"|your|his|her|{_WHOSE})"
)
_KIND = _some_of(
    r"complete|full|written|proposed|submitted|filed"
    r"|(?:properly )?completed(?= (?:(?:written|architectural|design|change|modification"
    rf"|alteration|improvement|approval|review) ){{0,3}}{_PAPER}\b)"
    r"|architectural|design|change|modification|alteration|improvement|building"
    r"|exterior|approval|review",
    3,
)
_FOR_APPROVAL = (
    rf"(?: for {_some_of('architectural|design|prior|written|its', 2)}"
    r"(?:approval|review|consent))?"
)
_THING = (
    rf"(?:(?:{_ANY} {_KIND}{_NOUN}s?|{_KIND}{_NOUN}s)"
    rf"(?: (?:and|or|and/or) (?:{_ANY} )?{_KIND}{_NOUN}s?){{0,2}}{_FOR_APPROVAL}"
    r"|the same|one(?= (?:that|which|not|left|still) ))"
)
_OPEN = (
    rf"(?:{_ANY} )?(?:open|unanswered|undecided|unresolved) {_KIND}{_NOUN}s?"
    rf"{_FOR_APPROVAL}"
)
_LATE = rf"{_ANY} later? {_NOUN}s?"
_OWNER = rf"(?:(?:(?:an?|the|any|each|every|such|said|that) )?{_AN_OWNER}|you)"
_REVIEW = r"(?:the|its|that|this|such|said) review"

# In what time. It is counted from when a body received the request, and from no
# notice of the owner's; what a body sends or makes is a request of its own.
_IT = r"(?:it|them|<thing>)"
_HAS_COME = r"(?:received|submitted|filed|delivered|sent|made)"
_SINCE = (
    r"(?: (?:of|after|from|following|since) (?:(?:the|its|such) )?(?:date of )?"
    r"(?:(?:the|its|such) )?(?:actual )?"
    rf"(?:receipt(?: thereof)?(?: of {_IT})?(?: by (?:it|<body>))?"
    rf"|(?:submission|submittal|delivery|filing)(?: thereof)?(?: of {_IT})?"
    r"(?: to <body>| by <owner>)?"
    rf"|receiving {_IT}|(?:sending|submitting|filing) {_IT} to <body>)"
    r"| (?:after|from|since) (?:the (?:date|day)(?: on which| that| when)? )?"
    rf"(?:(?:it|they|<thing>) (?:is|are|was|were|has been|have been)"
    rf" (?:received(?: by (?:it|<body>))?|{_HAS_COME}(?: (?:to|with) (?:it|<body>))?)"
    rf"|(?:it|<body>) (?:has |have )?(?:receives?|received) {_IT}"
    # What an owner receives is a request of the body's.
    r"|<owner> (?:has |have )?"
    rf"(?:submits?|files?|sends?|submitted|filed|delivered|sent|made) {_IT}"
    r"(?: to (?:it|<body>))?)"
    r"| (?:of|after|from|following|since) (?:the date of )?<thing>(?: to <body>)?"
    r"| thereafter)"
)
_RECEIVED = rf"{_SINCE}?"
_LONG = r"(?:<span>|<period>)"
_THE_END = r"(?:the )?(?:end|expiration|expiry|close|lapse)"
_PASSES = (
    r"(?:pass(?:es)?|expires?|ends?|elapses?|lapses?|goe?s? by|runs?(?: out)?"
    r"|(?:is|are) (?:over|up)"
    r"|(?:has|have) (?:passed|expired|ended|elapsed|lapsed|run(?: out)?|gone by))"
)
_FOR = rf"for (?:(?:more|longer) than |over |at least )?{_LONG}{_RECEIVED}"
_AFTER_IT = (
    rf"(?:(?:after|following)(?: more than)?|(?:at|on|upon|after) {_THE_END} of)"
    rf" {_LONG}{_RECEIVED}"
    rf"|(?:at|after|upon) {_THE_END} of <review>"
    rf"|(?:when|once) {_LONG}{_RECEIVED} {_PASSES}"
    rf"|(?:at|after) {_THE_END} of the {_FIRST} (?:week|month)"
    rf"|(?:on|after|beyond|past) the {_NTH} day{_RECEIVED}|at that (?:time|point)"
    r"|at (?:the )?(?:year|month|quarter)'s end|at the end of the (?:year|quarter)"
)
_WHEN = (
    r"in time|on time|timely|by then|in a timely (?:manner|fashion)"
    rf"|(?:by|before|on or before|at the end of) the {_NTH} day{_RECEIVED}"
    r"|(?:by|before|at) (?:the|its) next (?:(?:regular|monthly|annual"
    r"|quarterly) )?meeting"
    r"|promptly|within a reasonable (?:time|period)|within the (?:quarter|year|season)"
    rf"|(?:before|by the time) {_LONG} {_PASSES}"
    rf"|(?:by|before) {_THE_END} of the {_FIRST} (?:week|month)"
    rf"|(?:within|inside|in|(?:by|before|prior to) {_THE_END} of) {_LONG}{_RECEIVED}"
    r"|(?:by|before) <period>|(?:by|before) the last day(?: of <period>)?"
    rf"|(?:by|before) {_THE_END} of (?:<review>|the (?:year|quarter))"
    r"|by (?:the )?(?:year|month|quarter)'s end"
)
_SIGNS = tuple(
    (f"<{sign}>", re.compile(f"{_OPENS}(?:{part}){_CLOSES}", re.IGNORECASE))
    for sign, part in (
        ("period", _PERIOD),
        ("span", _SPAN),
        ("body", _BODY),
        ("open", _OPEN),
        ("late", _LATE),
        ("thing", _THING),
        ("owner", _OWNER),
        ("review", _REVIEW),
        ("for", _FOR),
        ("after", _AFTER_IT),
        ("when", _WHEN),
        ("after", rf"<span>{_SINCE}"),
    )
)
_TIME = r"(?:<when>|<after>)"
_LASTING = r"(?:<when>|<after>|<for>)"


def _signed(sentence: str) -> str:
    """A sentence with the small parts in it put as their signs. One that
    holds the mark of a sign itself is no sentence that is known."""
    if "<" in sentence or ">" in sentence:
        return ""
    for sign, part in _SIGNS:
        sentence = part.sub(sign, sentence)
    return sentence


_PERSON = r"(?-i:(?:Dr|Mr|Mrs|Ms)\. [A-Z][a-z]+)"
# Whom a request is approved by: with a title, an initial or a company's ending. One
# word with a capital can be anything, as in "approved by Exception".
_NAME = (
    r"(?-i:(?:Dr|Mr|Mrs|Ms)\. [A-Z][a-z]+(?: [A-Z][a-z]+)?"
    r"|(?:[A-Z]\. ){1,3}[A-Z][a-z]+|[A-Z][a-z]+(?: [A-Z][a-z]+)?"
    r" (?:Inc|Co|Corp|Ltd|LLC)\.?|[A-Z]|Dr|Mr|Mrs|Ms)"
)
_WHO = rf"(?:<body>|{_PERSON}|it)"

# That nobody answered. Where a verb is of one side only, "fails to approve", the
# time has to stand beside it: without one it may speak of an answer that came.
_NO = r"(?:deny|disapprove|reject|refuse)"
_NOED = r"(?:denied|disapproved|rejected|refused)"
_NO_NOUN = r"(?:denial|disapproval|rejection|refusal)"
_REPLY = (
    rf"{_some_of('written|timely|final|such', 2)}(?:answer|response|reply|decision"
    r"|action|determination|ruling|vote|word|verdict"
    rf"|approval or {_NO_NOUN}"
    r"|notice of (?:its |the |a )?(?:decision|determination"
    rf"|approval or {_NO_NOUN}))"
)
_A_REPLY = rf"(?:(?:an?|its|any|the) )?{_REPLY}"
_ANSWER = (
    r"(?:respond|reply|answer|act|decide|rule|take (?:any )?action"
    rf"|(?:either )?(?:approve|grant)(?: {_IT})?(?: approve with conditions"
    rf"| conditionally approve)? or {_NO}(?: {_IT})?|{_NO} or approve"
    r"|(?:give|make|issue|render|provide|send|reach|come to|deliver|communicate|mail"
    r"|announce)"
    rf"(?: <owner>)? {_A_REPLY}"
    r"|(?:notify|inform|tell|advise) <owner>(?: in writing)? of (?:its|the)"
    rf" {_REPLY}"
    r"|review|consider|address|process|resolve|deal with|pass (?:up)?on|vote"
    r"|take up|get back to (?:<owner>|<thing>)"
    r"|complete <review>)"
)
_ANSWERED = (
    r"(?:responded|replied|answered|acted|decided|ruled|voted|taken (?:any )?action"
    rf"|(?:either )?approved or {_NOED}|reviewed|considered|addressed|processed"
    r"|resolved|dealt with|passed (?:up)?on|taken up"
    r"|(?:given|made|issued|rendered|provided|sent|reached|come to|communicated"
    r"|announced)"
    rf"(?: <owner>)? {_A_REPLY}"
    r"|(?:notified|informed|told|advised) <owner>(?: in writing)? of (?:its|the)"
    rf" {_REPLY})"
)
_ANSWERS = (
    r"(?:responds|replies|answers|acts|decides|rules|votes|takes (?:any )?action"
    rf"|(?:gives|makes|issues|sends) {_A_REPLY})"
)
_IS_ANSWERED = (
    r"(?:responded to|replied to|answered|acted (?:on|upon)|decided(?: on| upon)?"
    r"|(?:ruled|voted|passed) (?:on|upon)|addressed|processed|resolved|dealt with"
    rf"|reviewed|(?:either )?approved or {_NOED})"
)
_ONE_SIDE = rf"(?:approve|grant|{_NO})"
_ONE_SIDED = rf"(?:approved|granted|{_NOED})"
_TO_IT = (
    rf"(?: (?:(?:to|on|upon|regarding|with respect to) )?{_IT}"
    r"| (?:to|regarding) <owner>"
    r"| thereto| thereon)?(?: in writing)?(?: to <owner>)?"
)
_NOT = (
    r"(?:(?:does|do|did|shall|could) not|(?:does|do|did|could)n't|cannot|can not"
    r"|(?:is|are) not able to|(?:has|have) yet to)"
)
_HAS_NOT = r"(?:(?:has|have|had|shall have) not|(?:has|have|had)n't)"
_FAILS = (
    r"(?:(?:shall |should )?fails?|failed|(?:is|are) unable|neglects?|omits?|(?:has"
    r"|have|shall have) failed)"
    rf"(?: {_TIME})? to(?: <when>)?"
)
_NOT_TO = rf"(?:{_NOT}(?: {_TIME})?|{_FAILS})"
_GIVEN = (
    r"(?:given|made|sent|issued|rendered|taken|reached|communicated"
    r"|provided|delivered|mailed|announced|handed down)"
)
_BY_THEM = r"(?: (?:by|from) <body>)?"
_ABOUT_IT = r"(?: (?:to|on|upon|for) (?:<thing>|<owner>)| (?:on|upon) it)?"
# What is received by a body was not its own to give: that silence is another's.
_GIVEN_BY = rf"(?:{_GIVEN}{_ABOUT_IT}{_BY_THEM}|received(?: from <body>)?)"
_BE = r"(?:is|are|was|were|has been|have been|shall have been)"
_WITHOUT = r"(?:with no|without(?: an?| any)?)"
_NO_WORD = rf"{_WITHOUT} {_REPLY}{_ABOUT_IT}{_BY_THEM}{_ABOUT_IT}"
_LEFT_OPEN = r"(?:open|unanswered|undecided|unresolved)"
_NOBODY = (
    rf"(?:(?:{_WHO} (?:(?:still )?{_NOT_TO} {_ANSWER}|{_TIME} {_HAS_NOT} {_ANSWERED}"
    rf"|(?:still )?{_HAS_NOT}(?: {_TIME})? {_ANSWERED}|never (?:{_ANSWERS}|{_ANSWER})"
    r"|(?:takes?|took|gives?|gave|makes?|made|issues?|sends?"
    r"|(?:has|have) (?:taken|given|made|issued|sent|reached))"
    rf" no {_REPLY}"
    r"|neither approves nor (?:denies|disapproves|rejects|refuses)"
    rf"|(?:has|have) neither approved nor {_NOED})"
    rf"|neither <body> nor <body> {_ANSWERS}"
    rf"|(?:nobody|no one) (?:ever )?(?:{_ANSWERS}|has {_ANSWERED})){_TO_IT}"
    # Not said of "it", which may be the request or the owner.
    r"|<body> (?:is|are|has been|have been|remains?|stays?|keeps?) silent"
    r"(?: on it| on <thing>)?"
    r"|<body> (?:says?|does|do|has said|has done|have said|have done) nothing"
    rf"|<body> (?:lets? {_LONG} (?:pass|expire|lapse|go by"
    rf"|run(?: out)?)(?: {_NO_WORD})?"
    rf"|miss(?:es)? {_LONG})"
    rf"|(?:<body>|<review>) takes? longer than {_LONG}"
    rf"|<body> is late (?:with (?:its|the|a) {_REPLY}|in (?:answering|responding"
    rf"|deciding))"
    r"|<body> says neither yes nor no|nothing is heard from <body>"
    r"|<period> is (?:missed|not met|not kept)"
    rf"|(?:<thing>|<owner>) (?:gets|receives|draws|has|has received|has had) no"
    rf" {_REPLY}{_BY_THEM}"
    r"|<owner> (?:hears?|(?:has|have) heard) nothing(?: from <body>)?"
    rf"|no {_REPLY} (?:comes|arrives|follows|is forthcoming){_BY_THEM}"
    rf"|(?:<body>'s? {_REPLY}|{_A_REPLY}) (?:does not (?:come|arrive)|never comes"
    rf"|has not come|is late|is overdue)"
    r"|<thing> (?:is|has been) ignored"
    rf"|there (?:is|has been) no {_REPLY}{_ABOUT_IT}{_BY_THEM}"
    rf"|no {_REPLY}{_ABOUT_IT}(?:(?: {_BE})? {_GIVEN_BY}|{_BY_THEM}{_ABOUT_IT})"
    # An objection may be a neighbor's, so its body has to be named.
    rf"|no (?:written )?objection{_ABOUT_IT}(?:(?: {_BE} {_GIVEN})?{_ABOUT_IT}"
    rf" (?:by|from) <body>|(?: {_BE})? received from <body>)"
    rf"|(?:it|<thing>) (?:is|has been) neither approved nor {_NOED}(?: by <body>)?"
    rf"|neither approval nor {_NO_NOUN} {_BE} {_GIVEN_BY}"
    rf"|(?:an? )?{_REPLY} (?:(?:is|are|was) not"
    rf"|{_HAS_NOT} been) {_GIVEN_BY}"
    rf"|(?:it|they|<thing>) (?:is|has|are|have|was|shall) not (?:been )?"
    rf"{_IS_ANSWERED}(?: in writing)?(?: by <body>)?"
    rf"|(?:it|they|<thing>) (?:is|are|goes|go|remains?|is left|are left)"
    rf" (?:still )?{_LEFT_OPEN}"
    rf"|<owner> (?:(?:{_NOT} (?:receive|get)|{_HAS_NOT} (?:received|gotten))"
    rf" (?:an?|any|the) {_REPLY}|(?:receives|gets|has received|has) no {_REPLY})"
    rf"{_BY_THEM}"
    rf"|<owner> (?:{_NOT} hear|{_HAS_NOT} heard)(?: back)? from <body>)"
)
_NOBODY_SIDED = (
    rf"(?:<body> {_NOT_TO} (?:{_ONE_SIDE}|object to) {_IT}(?: in writing)?"
    rf"|<body> (?:{_NOT_TO} (?:{_ONE_SIDE}|object)"
    rf"|{_HAS_NOT}(?: {_TIME})? (?:{_ONE_SIDED}|objected))(?: in writing)?"
    rf"|(?:it|<thing>) (?:is|remains|has been) (?:still )?(?:pending|waiting)"
    rf"|<body> {_HAS_NOT}(?: {_TIME})? (?:{_ONE_SIDED}|objected to) {_IT}"
    r"(?: in writing)?"
    rf"|(?:it|they|<thing>) (?:is|has|are|have|was) not (?:been )?{_ONE_SIDED}"
    r"(?: in writing)?(?: by <body>)?)"
)
_LACKING = (
    r"(?:absent|in the absence of|without|failing|for want of|for lack of)"
    r"(?: an?| any)?"
)
_IF = r"(?:if|when|where|whenever|should|in the event(?: that)?)(?: for any reason)?"
_FAILURE = rf"failure(?: (?:of|by) <body>)?(?: {_TIME})? to(?: <when>)?"
_OUT_OF_TIME = (
    rf"(?:{_IF} {_TIME} (?:{_NOBODY}|{_NOBODY_SIDED})"
    rf"|{_IF} (?:{_NOBODY} {_LASTING}|{_NOBODY_SIDED} {_LASTING})"
    rf"|should <body> not {_ANSWER}{_TO_IT} {_TIME}"
    rf"|<after> (?:{_NO_WORD}|in silence|of silence(?: (?:from|by) <body>)?)"
    rf"|(?:if|where|should) {_LONG}{_RECEIVED} {_PASSES} before (?:{_WHO} (?:{_ANSWERS}"
    rf"|has {_ANSWERED}){_TO_IT}|{_A_REPLY} is {_GIVEN_BY})"
    rf"|(?:<after>|(?:if|where|should) {_LONG}{_RECEIVED} {_PASSES}) and {_NOBODY}"
    rf"|unless (?:<body> {_ANSWERS}{_TO_IT}|{_A_REPLY} is {_GIVEN_BY}) <when>"
    rf"|(?:if|where|should) {_LONG}{_RECEIVED} {_PASSES} (?:{_NO_WORD}|in silence)"
    rf"|{_LACKING} {_REPLY}{_ABOUT_IT}"
    rf"{_BY_THEM} {_TIME}"
    rf"|(?:up)?on (?:the |any )?failure of <body>(?: {_TIME})? to(?: <when>)? {_ANSWER}"
    rf"{_TO_IT} {_TIME})"
)

# What a body has to do, in a time. It is always named as the one who answers: "a
# reply is due in 10 days" may be an owner's to give.
_DUTY = (
    rf"(?:<body> (?:shall|must|will) (?:<when> {_ANSWER}{_TO_IT}"
    rf"|{_ANSWER}{_TO_IT} <when>)"
    rf"|<body> (?:decides|answers|responds to|acts (?:on|upon)|rules on)(?: {_IT})?"
    rf" <when>"
    rf"|<body> (?:gives|makes|issues|sends) {_A_REPLY}{_ABOUT_IT} <when>"
    rf"|<body> (?:has|have|shall have) <span>{_RECEIVED} (?:in which |within which )?to"
    rf" {_ANSWER}{_TO_IT}{_RECEIVED}"
    rf"|<thing> (?:shall|must|will) be {_IS_ANSWERED}(?: in writing)? by <body>"
    rf" <when>"
    rf"|<body> has <span>{_RECEIVED} for <review>"
    rf"|<thing> (?:gets|receives|shall receive|is given) {_A_REPLY} from <body> <when>"
    rf"|<thing> (?:is|are) {_IS_ANSWERED} by <body> <when>"
    rf"|<body>'s? {_REPLY} (?:is due|(?:is|shall be|must be|will be) {_GIVEN})"
    rf"{_ABOUT_IT} <when>"
    rf"|(?:(?:the|an?) )?{_REPLY} (?:is|shall be|must be|will be) {_GIVEN}{_ABOUT_IT}"
    rf" by <body> <when>"
    rf"|<owner> (?:shall|will) (?:have|receive|get) {_A_REPLY} from <body> <when>)"
)
_AT_SILENCE = (
    r"(?:in the event of|in case of|upon|after) (?:(?:the |any )?(?:silence|inaction)"
    rf"(?: (?:of|by|from) <body>)?|(?:any |the )?{_FAILURE} {_ANSWER}{_TO_IT}"
    rf"|no {_REPLY}{_BY_THEM})(?: {_LASTING})?"
)
_IF_NOBODY_ANSWERS = (
    rf"(?:{_OUT_OF_TIME}|{_IF} {_NOBODY}"
    rf"|{_LACKING} {_REPLY}{_ABOUT_IT}{_BY_THEM}"
    rf"|{_AT_SILENCE}"
    rf"|{_DUTY};? (?:(?:and )?if (?:it|<body>) (?:does not|fails to)(?: do so)?"
    r"|or(?: else)?|failing which|after which(?: time)?))"
)

# A request that nobody answered. A "not" stands here only with its time. A late
# one is told apart: it may be the owner who was late.
_WHICH = r"(?:(?:that|which) )?"
_LEFT = (
    rf"(?:{_WHICH}{_WHO} (?:{_FAILS} {_ANSWER}(?: (?:to|on|upon))?(?: in writing)?"
    rf"(?: {_TIME})?|(?:leaves? {_LEFT_OPEN}|ignores?)(?: {_LASTING})?"
    rf"|never {_ANSWERS}(?: (?:to|on|upon))?)"
    rf"|{_WHICH}<body> (?:{_NOT_TO} {_ONE_SIDE}|{_HAS_NOT} {_ONE_SIDED})"
    rf"(?: in writing)? {_TIME}"
    rf"|(?:that )?(?:nobody|no one) (?:ever )?{_ANSWERS}(?: (?:to|on"
    rf"|upon))?(?: {_TIME})?"
    rf"|{_WHICH}{_WHO} (?:{_NOT} {_ANSWER}(?: (?:to|on|upon))?"
    rf"|{_HAS_NOT} {_IS_ANSWERED})"
    rf"(?: in writing)? {_TIME}"
    rf"|(?:on|upon|to|for) which (?:{_WHO} (?:has|have) (?:taken|given|made) no"
    rf" {_REPLY}|{_WHO} (?:takes?|gives?|makes?) no {_REPLY}"
    rf"|no {_REPLY} {_BE} {_GIVEN_BY})(?: {_TIME})?"
    rf"|(?:on|upon|to) which {_WHO} (?:{_HAS_NOT} (?:acted|responded|replied|decided"
    rf"|ruled)|{_NOT} (?:act|respond|reply|decide|rule)) {_TIME}"
    r"|(?:(?:that|which) (?:is|are|was|has|have) )?"
    rf"(?:not (?:been )?(?:{_IS_ANSWERED}|{_ONE_SIDED})(?: in writing)?"
    rf"(?: by <body>)? {_TIME})"
    rf"|(?:(?:that|which) (?:is|are|was|has|have) )?(?:never (?:been )?{_IS_ANSWERED}"
    rf"|not (?:so|then) {_IS_ANSWERED})"
    r"|(?:(?:that|which) (?:is|are|was|has been|have been|goes|go|remains?|has gone) )?"
    rf"(?:(?:left|still) )?(?:(?:{_LEFT_OPEN}|pending|ignored)(?: {_LASTING}| then)?"
    rf"|(?:waiting|outstanding) {_LASTING})"
    rf"|(?:that|which) (?:gets?|receives?|draws?|has|have|has received|has had)"
    rf" no {_REPLY}{_BY_THEM} {_LASTING}"
    rf"|(?:(?:that|which) (?:is|has been) )?neither approved nor {_NOED}"
    rf"(?: by <body>)? {_TIME}"
    rf"|(?:left )?{_WITHOUT} {_REPLY}{_BY_THEM} {_LASTING}"
    rf"|sent to {_NAME} and left open)"
)
_OPEN_REQUEST = (
    rf"(?:<open>|<thing> (?:(?:submitted|sent) to <body> (?:and )?)?{_LEFT})"
)
_SILENCE = (
    rf"(?:(?:(?:the |its |any )?(?:silence|inaction)(?: (?:of|by|from) <body>)?"
    rf"|<body>'s? (?:silence|inaction)"
    rf"|(?:(?:an?|the|any) )?{_FAILURE} {_ANSWER}{_TO_IT}"
    rf"|<body>'s? failure(?: {_TIME})? to(?: <when>)? {_ANSWER}{_TO_IT}"
    rf"|(?:(?:the|any|an?) )?(?:lack|absence) of {_A_REPLY}{_BY_THEM}{_ABOUT_IT})"
    rf"(?: {_LASTING})?"
    rf"|(?:(?:an?|the|any) )?{_FAILURE} {_ONE_SIDE} {_IT}(?: in writing)? {_TIME}"
    rf"|(?:the )?(?:passage|lapse|expiration) of {_LONG} {_NO_WORD}"
    rf"|{_LONG} (?:of (?:silence|inaction)(?: (?:by|from|of) <body>)?|{_NO_WORD})"
    rf"|(?:any )?delay (?:by|of) <body> (?:beyond|past) {_LONG}"
    rf"|<body>'s? delay (?:beyond|past) {_LONG})"
)

# What can stand before all that, and what after the result.
_BEFORE = (
    r"(?:so that no request is left open"
    r"|(?:the parties agree|<owner> agrees|all owners agree) that"
    r"|silence has a fixed meaning under this article:"
    r"|\([a-z0-9]{1,3}\)|it is (?:agreed|understood) that|for the avoidance of doubt"
    r"|as amended it reads:|where approval is required"
    r"|however|provided however that"
    r"|notwithstanding the foregoing"
    rf"|(?:under|pursuant to) {_RULE}|after that(?: time)?|<after>"
    rf"|at {_CLOCK} on the last day"
    r"|<thing> is deemed complete when received and"
    r"|<body> shall not take longer than <span> and"
    rf"|{_DUTY};? and)"
)
_AFTER = (
    rf"(?: by (?:<body>|{_NAME})| (?:under|pursuant to) {_RULE}"
    rf"| as (?:provided|stated|set forth) in {_RULE}"
    rf"| \(see {_RULE}\)?| {_TIME}"
    rf"| in approx\.?(?: <span>)?| at {_CLOCK}| as (?:submitted|filed|proposed"
    rf"|presented)"
    r"| automatically| as a matter of course| as of that (?:date|day)"
    r"| for all purposes| in all respects| by default| by operation of law"
    r"| without (?:any )?further (?:action|notice)(?: (?:by|of|from) <body>)?"
    r"| for a fee of \$[0-9]+(?:\.[0-9]{2})?| for lots etc"
    r"| with its conditions if any)"
)
_SURELY = r"(?: (?:automatically|conclusively|thereby|thereupon|then|fully))?"
_IS = (
    rf"(?:(?:is|are|shall be|will be|is to be|are to be){_SURELY}"
    rf"|(?:shall|will){_SURELY} be)"
)
_TAKEN = r"(?:deemed|considered|presumed|assumed|regarded|held)"
_AS = (
    rf"(?:{_TAKEN}(?: as| to be| to have been| to constitute)?"
    r"|(?:treated|counted|viewed|taken|construed|interpreted|read|understood) as"
    r"|(?:treated|considered) (?:as if|as though) (?:it|they) (?:were|had been)"
    r"|taken to be|equivalent to|equal to|the same as)"
)


class _Words(NamedTuple):
    """The words of one side."""

    side: str
    # What a body did that is on it.
    did: str
    # The verbs of it that take a request.
    verb: str
    # What becomes of an approval, or of a denial, that is on it.
    comes_after: str
    # What else a request comes to.
    comes_to: str
    # What a body would have had to do in time, for the result not to come.
    unless: str
    unless_done: str
    # What a silence is said to do.
    does: str
    # What may follow the result.
    then: str


_GRANTED = r"(?:given|granted|issued|obtained|received)"
_ITS = r"(?:(?:the |its |such |<body>'s? )?(?:written )?)"
_OF_IT = rf"(?: (?:of|to|for) {_IT})?(?: by <body>)?"
_WORDS: dict[Meaning, _Words] = {
    "approved": _Words(
        side=r"(?:approved|granted|approval|consent)",
        did=(
            rf"(?:(?:approved|granted|consented)(?:(?: to)? {_IT})?"
            rf"|(?:given|granted) (?:its |the )?(?:approval|consent)(?: (?:of"
            rf"|to) {_IT})?)"
        ),
        verb=r"(?:approved|granted|consented to)",
        comes_after=(
            rf"{_ITS}(?:approval|consent){_OF_IT} (?:{_IS} {_AS} {_GRANTED}"
            rf"|{_IS} (?:presumed|assumed|implied)|is (?:given|granted|automatic))"
            rf"|<owner> (?:has|shall have|{_IS} (?:{_TAKEN}|taken) to have)"
            rf" {_ITS}?(?:approval|consent)(?: of <body>)?"
        ),
        comes_to=(
            rf"(?:has|shall have|{_IS} (?:{_TAKEN}|taken) to have)"
            r" (?:the (?:approval|consent) of <body>|<body>'s? (?:approval|consent))"
            rf"|{_IS} (?:given|granted) (?:its |the )?(?:approval|consent)"
        ),
        unless=r"(?:denies|disapproves|rejects|refuses|objects to)",
        unless_done=rf"(?:{_NOED}|objected to)",
        does=r"(?:approves|grants)",
        then=(
            r"(?: and (?:<owner>|(?:the )?work) may (?:proceed|begin|start|go ahead)"
            r"(?: with (?:it|<thing>|the work))?)?"
        ),
    ),
    "denied": _Words(
        side=(
            r"(?:denied|disapproved|refused|rejected"
            r"|denial|disapproval|refusal|rejection)"
        ),
        did=rf"{_NOED}(?: {_IT})?",
        verb=_NOED,
        comes_after=(
            rf"(?:{_ITS}{_NO_NOUN}{_OF_IT} (?:{_IS} {_TAKEN}(?: to be| to have been)?"
            rf" (?:given|issued)|{_IS} (?:presumed|assumed|implied))"
            rf"|{_ITS}(?:approval|consent){_OF_IT} {_IS} (?:{_TAKEN}"
            r"(?: to be| to have been)? )?(?:denied|refused|withheld))"
        ),
        comes_to=(
            rf"(?:(?:fails|lapses|expires|is lost) and (?:{_IS} )?(?:{_AS} )?{_NOED}"
            rf"|{_IS} (?:denied|refused) (?:approval|consent))"
        ),
        unless=r"(?:approves|grants)",
        unless_done=r"(?:approved|granted)",
        does=r"(?:denies|disapproves|rejects|refuses)",
        then=(
            r"(?: and <owner> may (?:appeal(?: to <body>)?|resubmit(?: <thing>| it)?"
            r"|(?:submit|file|make) a new (?:request|application|plan)))?"
        ),
    ),
}


def _is_so(words: _Words) -> str:
    """The result of one side, said of a request or of a silence."""
    return (
        rf"(?:(?:(?:{_IS} )?{_AS}|{_IS}|(?:shall )?stands?|becomes?|shall become"
        r"|(?:shall |will )?(?:counts? as|constitutes?|amounts? to|operates? as"
        r"|serves? as|means?|implies|signifies|equals|results? in|leads? to"
        r"|has the (?:same )?(?:effect|force) (?:of|as)))"
        rf" (?:(?:an?|the) )?(?:automatic(?:ally)? )?{words.side}(?: of {_IT})?"
        rf"|{words.comes_to})"
    )


def _plain(words: _Words) -> re.Pattern[str]:
    """The plain sentences of one side. The named groups are where it says
    that nobody answered."""
    is_so = _is_so(words)
    comes = (
        rf"(?:(?:it|they|{_OPEN_REQUEST}|<thing>|(?:that|this|its|such|the) silence"
        rf"|that"
        rf"|(?:the|its) (?:answer|decision|response|result|outcome)) {is_so}"
        rf"|(?:it|<body>) {_IS} (?:{_TAKEN}|taken) to have {words.did}"
        rf"|{words.comes_after}"
        rf"|(?:<owner> (?:may|can|should) )?(?:treat|consider|regard|take)"
        rf" (?:{_IT}|(?:that|its|the) silence) (?:as )?(?:an? )?{words.side})"
    )
    # "Unless the committee denies it in time" is silence too, on this side.
    in_time = (
        rf"(?:<body> {words.unless} {_IT}(?: in writing)?"
        rf"|(?:(?:it|<thing>) (?:is|has been) )?{words.unless_done}(?: in writing)?"
        r"(?: by <body>)?) <when>"
    )
    return re.compile(
        rf"(?:{_BEFORE} ){{0,2}}"
        rf"(?:(?P<nobody>{_IF_NOBODY_ANSWERS}|unless {in_time}) (?:then )?{comes}"
        rf"|(?P<unanswered>{_OPEN_REQUEST}|{_SILENCE}) {is_so}"
        rf"|(?P<silence>{_SILENCE}|no {_REPLY}{_BY_THEM}(?: {_TIME})?) means"
        rf" (?:(?:that )?<thing> {_IS} (?:{_AS} )?|an? )?{words.side}"
        rf"|(?P<verb>{_SILENCE}) {words.does} {_IT}"
        rf"|<owner> (?:may|can|should) (?:treat|take|regard"
        rf"|read) (?P<read>{_SILENCE}) as"
        rf" (?:an? )?{words.side}"
        # The condition may come last where its time stands beside it.
        rf"|(?:<body> {_IS} (?:{_TAKEN}|taken) to have {words.verb}"
        rf" (?P<held>{_OPEN_REQUEST}))"
        rf"|(?:(?:it|they|<thing>) {is_so}|{words.comes_after}"
        rf"|<body> {_IS} (?:{_TAKEN}|taken) to have {words.did}){_AFTER}{{0,2}}"
        rf" (?P<last>{_OUT_OF_TIME}"
        rf"|if not (?:{_IS_ANSWERED}|{_ONE_SIDED})(?: in writing)?(?: by <body>)?"
        rf" {_TIME}"
        rf"|unless (?:{in_time}|(?:acted (?:on|upon)|decided)(?: by <body>)? <when>)"
        rf"|<after> {_IF} {_NOBODY})"
        rf"|(?:it|they|<late>) {is_so}"
        rf"|(?:be )?(?:deemed|considered|treated as) {words.side})"
        rf"{_AFTER}{{0,4}}{words.then}",
        re.IGNORECASE,
    )


_PLAIN = {side: _plain(words) for side, words in _WORDS.items()}

# A sentence that leans on the one before it, "if it does not": it says what comes
# of no answer only where that one is a plain duty to answer in a time.
_LEANS = {
    side: re.compile(
        rf"(?:{_IF} (?:(?:it|<body>|<review>) takes? longer(?: than <span>)?"
        r"|(?:it|<body>) (?:does not|fails to)(?: do so)?)"
        rf"|if {_LONG} {_PASSES}|after that(?: time)?|<after>|thereafter|otherwise"
        r"|failing that)"
        rf" (?:it|they|<thing>) {_is_so(words)}{_AFTER}{{0,4}}{words.then}",
        re.IGNORECASE,
    )
    for side, words in _WORDS.items()
}
_IS_DUTY = re.compile(_DUTY, re.IGNORECASE)
# No plain sentence is longer, in characters.
MAX_PLAIN = 400

# --- The other sentences of a section ------------------------------------------------

# What stands beside a plain sentence is one of these from its first word to its last,
# and else nothing is said: a limit needs no word that could be watched for. To add
# one, be sure that no sentence of its form can limit, move or end the result. A duty
# to answer is none of them, and is let stand only before the result: `_whole_meaning`.

# What nobody may do before there is an approval. It is let stand beside a denial
# alone: a written approval that is always needed is more than silence gives.
_BUILT = (
    r"(?:begun|started|commenced|made|built|erected|constructed|placed|installed"
    r"|altered|changed|painted|maintained|done)"
)
_A_THING_BUILT = (
    r"(?:(?:the|an?|any|or|and|of|to|other|new|exterior|outside|building|fence|wall"
    r"|improvements?"
    r"|hedge|shed|structure|addition|work|construction|home|house|lot|property"
    r"|<thing>) ){1,12}"
)
_THE_APPROVAL = (
    rf"(?:the |its )?{_some_of('prior|written|advance|express', 3)}(?:approval|consent)"
    r"(?: (?:of|by|from) <body>)?"
)


_BESIDE_BOTH = (
    r"work (?:begun|started|done) without approval (?:may|shall|must|will) be"
    r" (?:ordered )?(?:removed|stopped)(?: at <owner>'s cost)?"
    r"|(?:an?|the|any|each) approval (?:lapses|expires|is void|shall lapse"
    r"|shall expire) if (?:the )?work (?:is|has) not (?:been )?"
    r"(?:begun|started|commenced|completed|finished) <when>"
    # The two of the made-up declarations.
    r"|<thing> is complete when <body> has <thing> and sample it asked for"
    r"|<owner> may ask <body> to review the result"
)
_BESIDE_A_DENIAL = (
    rf"no {_A_THING_BUILT}(?:shall|may) be {_BUILT}(?: (?:or|and) {_BUILT}){{0,4}}"
    r"(?: (?:up)?on (?:the|any|a) (?:lot|property))?"
    rf" (?:without|before|until) (?:{_THE_APPROVAL}(?: is given| has been given)?"
    r"|<thing> (?:is|are|has been|have been) (?:submitted to and )?approved"
    r"(?: in writing)?(?: by <body>)?)"
    rf"|<owner> (?:must|shall) (?:have|obtain|get) {_THE_APPROVAL} before"
    rf" (?:changing|altering|building|adding to|painting) {_A_THING_BUILT}"
    r"(?:home|house|lot|property|fence|structure|building)"
    rf"|<thing> (?:needs|requires) {_THE_APPROVAL}"
    r"|<body> may later approve it"
)
_SAID_BESIDE: dict[Meaning, re.Pattern[str]] = {
    "approved": re.compile(_BESIDE_BOTH, re.IGNORECASE),
    "denied": re.compile(rf"{_BESIDE_BOTH}|{_BESIDE_A_DENIAL}", re.IGNORECASE),
}

# --- What makes a plain sentence doubtful --------------------------------------------

# The request itself as the one that is not answered: "a request not answered in
# time". It is a body's to answer. "No response" alone can be an owner's or a
# neighbor's, and so can what "it" does.
_NOT_ANSWERED = re.compile(
    r"(?:^|\b(?:and|if|when|where|whenever|should|event|that|reason|unless) "
    rf"|{_TIME} )<(?:thing|open)>",
    re.IGNORECASE,
)
_IF_NOT_DONE = re.compile(
    rf"(?:if not|unless (?:it is )?(?:{_ONE_SIDED}|objected|acted|decided))\b",
    re.IGNORECASE,
)
# A verb of one side. That a request is approved since it was not approved is no rule.
_VERB_OF = {
    "approved": re.compile(r"\b(?:approv|grant)", re.IGNORECASE),
    "denied": re.compile(r"\b(?:den[iy]|disapprov|reject|refus|object)", re.IGNORECASE),
}
# A result that is less than sure: one with a price, for some lots, that a body has
# yet to give ("is approved by the board"), or of a silence and not a request.
_LESS_SURE = re.compile(
    r"\bfor a fee\b|\bfor lots\b"
    rf"|\b(?:is|are|be) {_ONE_SIDED} by (?!default|operation)"
    rf"|\bsilence (?:is|are|shall be|will be) {_ONE_SIDED}",
    re.IGNORECASE,
)
_AFTER_THAT = re.compile(r"after (?:that|those|these|such|said|the)\b", re.IGNORECASE)
_HAS_TIME = re.compile(_TIME)
# What a duty is to do, where it does not name the request.
_TO_ANSWER = re.compile(
    r"<thing>|\b(?:respon|repl|answer|decid|decision|act\b|acts\b|approv)",
    re.IGNORECASE,
)
# A time that has to do with no answer in no way that is known.
_FAR_END = re.compile(r"\b(?:year|quarter|season|meeting)", re.IGNORECASE)
_IN_TIME = re.compile(r"\b(?:in|on) time\b", re.IGNORECASE)
_A_BODY = re.compile(rf"{_OPENS}{_ONE_BODY}{_CLOSES}", re.IGNORECASE)
_FIRST_WORD = re.compile(r"^(?:the|its|an?|such|said|our) | or its .*$", re.IGNORECASE)
_HEAD = re.compile(rf"\b({_NOUN})s?\b(?! {_NOUN}s?\b)", re.IGNORECASE)
_AN_OWNERS = re.compile(r"\b(?:your|his|her)\b|'s\b", re.IGNORECASE)
_COMPLETE = re.compile(r"\b(?:completed?|full)\b", re.IGNORECASE)
# Said of the body that has the duty in the sentence before: "if it does not
# respond". What "it" is where it is not answered is not known.
_IT_DOES_NOT = re.compile(
    rf"{_IF} (?:{_TIME} )?it (?:still )?(?:{_NOT_TO}|{_HAS_NOT}|never|takes?|gives?"
    r"|makes?|issues?|sends?|neither)\b",
    re.IGNORECASE,
)

# How long a sentence says that a body has.
_VALUES = {
    word: value
    for value, words in (
        (1, "a an one first"),
        (2, "two second"),
        (3, "three third"),
        (4, "four fourth"),
        (5, "five fifth"),
        (6, "six sixth"),
        (7, "seven"),
        (8, "eight"),
        (9, "nine"),
        (10, "ten tenth"),
        (11, "eleven"),
        (12, "twelve"),
        (13, "thirteen"),
        (14, "fourteen fourteenth"),
        (15, "fifteen fifteenth"),
        (16, "sixteen"),
        (17, "seventeen"),
        (18, "eighteen"),
        (19, "nineteen"),
        (20, "twenty twentieth"),
        (30, "thirty thirtieth"),
        (40, "forty"),
        (50, "fifty"),
        (60, "sixty sixtieth"),
        (70, "seventy"),
        (80, "eighty"),
        (90, "ninety ninetieth"),
    )
    for word in words.split()
}
_COUNTED = re.compile(
    rf"{_OPENS}(?P<number>{_NUMBER}|{_NTH}|an?)[- ]"
    r"(?P<kind>(?:(?:calendar|business|working|full|consecutive|regular|monthly|board"
    r"|committee) ){0,2})"
    r"(?P<unit>hour|day|week|fortnight|month|quarter|year|meeting)s?\b",
    re.IGNORECASE,
)


def _numbers(words: str) -> set[int]:
    """The numbers that a count is written with: "thirty (30)" is one, and
    "sixty (30)" is two."""
    text, _, digits = words.lower().rstrip(")").partition("(")
    value = 0
    for word in re.split(r"[- ]", text.strip()):
        if word == "hundred":
            value *= 100
        elif word[:1].isdigit():
            value += int(re.sub(r"\D", "", word))
        else:
            value += _VALUES.get(word, 0)
    return {value, int(digits)} if digits else {value}


def _times(sentence: str) -> set[tuple[int, str, bool]]:
    """Each length of time that a sentence counts: how many, of what, and
    whether of business days."""
    return {
        (
            number,
            found["unit"].lower(),
            re.search("business|working", found["kind"].lower()) is not None,
        )
        for found in _COUNTED.finditer(sentence)
        for number in _numbers(found["number"])
    }


def _bodies(sentence: str) -> set[str]:
    """The bodies that a sentence names, each by its own words."""
    for part in (dict(_SIGNS)["<period>"], dict(_SIGNS)["<span>"]):
        sentence = part.sub(" ", sentence)
    return {
        _FIRST_WORD.sub("", found.group()).lower()
        for found in _A_BODY.finditer(sentence)
    }


def _same_body(*sentences: str) -> bool:
    """Whether sentences name no more than one body between them."""
    return len(set[str]().union(*map(_bodies, sentences))) < 2


def _heads(thing: str) -> frozenset[str]:
    """What a thing is, in its last nouns: a "design change request" is a request."""
    return frozenset(found[1].lower() for found in _HEAD.finditer(thing))


def _is_anothers(things: list[str], result: str, *, comes_first: bool) -> bool:
    """Whether the result is of an owner's request and the unanswered one is not
    said to be the owner's: "if a request is not answered, the owner's request is
    denied" has two requests."""
    count = result.count("<thing>")
    cut = count if comes_first else len(things) - count
    asked, decided = things[:cut], things[cut:]
    if comes_first:
        asked, decided = decided, asked
    if "<open>" in result:
        asked = decided = things
    return any(map(_AN_OWNERS.search, decided)) and not all(
        map(_AN_OWNERS.search, asked)
    )


def _things(sentence: str) -> list[str]:
    """The requests that a sentence speaks of, each in its words and in their
    order, but for one that only a time is counted from."""
    things: list[str | None] = []
    opened = 0
    for sign, part in _SIGNS:
        for found in part.finditer(sentence):
            if sign in ("<open>", "<thing>"):
                things.append(found.group())
            elif held := found.group().count("<thing>"):
                start = opened + sentence[: found.start()].count("<thing>")
                things[start : start + held] = [None] * held
        sentence = part.sub(sign, sentence)
        opened = len(things) if sign == "<open>" else opened
    return [thing for thing in things if thing is not None]


# --- Where a sentence ends -----------------------------------------------------------

# What opens an item of a list, and closes itself: "(b)", "2.", "iv)".
_ITEM = re.compile(r"\(?(?:[0-9]{1,3}|[a-z]{1,4})[.)]", re.IGNORECASE)
_VOWEL = re.compile(r"[aeiouy]", re.IGNORECASE)
# The abbreviations that a plain sentence can hold and that have not the form
# of one, and its short words that have it and are none.
_SHORTENED = frozenset({"sec", "art", "no", "approx", "etc"})
_WHOLE = frozenset({"arc", "acc", "drc", "arb", "hoa", "act", "code", "rule"})


def _is_shortened(word: str) -> bool:
    """Whether a word that a full stop follows may be an abbreviation or an
    initial, by its form: "a.m", "J", "Inc", "vs". A number is none, and
    neither is a word written small that has a vowel, since "time" and "fee"
    end many a sentence."""
    if "." in word:
        return any(map(str.isalpha, word))
    last = re.split(r"[-/&]", word)[-1]
    if last.lower() in _WHOLE:
        return False
    return last.lower() in _SHORTENED or (
        last.isalpha()
        and (
            len(last) == 1
            or (last[0].isupper() and len(last) <= 4)
            or _VOWEL.search(last) is None
        )
    )


def _may_go_on(text: str, end: int) -> bool:
    """Whether the sentence of a one-spaced text may go on past the mark that
    stands before `end`: where the next word does not begin with a capital,
    or where the word before the mark may be an abbreviation. An item of a
    list, as in "(b) If", is looked past."""
    if end >= len(text):
        return False
    before = text[text.rfind(" ", 0, end) + 1 : end - 1]
    if _is_shortened(before.strip("()[]\"'“”‘’")):
        return True
    following = text[end + 1 : _word_end(text, end + 1)]
    if _ITEM.fullmatch(following):
        start = end + len(following) + 2
        following = text[start : _word_end(text, start)] or following
    first = next(filter(str.isalnum, following), "")
    return not first.isupper()


def _word_end(text: str, start: int) -> int:
    """Where the first space from `start` on stands, or the text's end."""
    space = text.find(" ", start)
    return len(text) if space == -1 else space


class _Quotation(NamedTuple):
    """A one-spaced text and the places where its sentences are taken to end,
    in order."""

    text: str
    ends: list[int]

    def sentences(self) -> list[str]:
        """Each sentence as the parts are matched: with no comma, no quotation
        mark around a word and no full stop at its end."""
        starts, stops = [0, *self.ends], [*self.ends, len(self.text)]
        cut = (
            _once(self.text[start:end].strip())
            for start, end in zip(starts, stops, strict=True)
        )
        return [
            re.sub(r"[,“”\"]", "", sentence).replace("’", "'").strip().removesuffix(".")
            for sentence in cut
            if sentence
        ]


def _once(sentence: str) -> str:
    """A sentence too long to be plain that says one thing again and again,
    said once: a text that was pasted twice says no more. Any other as it
    is."""
    if len(sentence) <= MAX_PLAIN:
        return sentence
    # For each place, how much of the beginning ends there once more.
    again = [0]
    for letter in sentence[1:]:
        same = again[-1]
        while same and sentence[same] != letter:
            same = again[same - 1]
        again.append(same + (sentence[same] == letter))
    length = len(sentence) - again[-1]
    return sentence[:length].strip() if 2 * length <= len(sentence) else sentence


# --- The rule ------------------------------------------------------------------------


class _Said(NamedTuple):
    """A sentence, and the side it plainly says, if it says one."""

    sentence: str
    side: Meaning | None = None
    # Whether it also says that nobody answered: "it is deemed approved" leaves
    # that to another.
    of_silence: bool = False
    # Whether it is said of a body or of the request, and not of a silence that may
    # be an owner's or a neighbor's.
    names_who: bool = False
    # Whether it leaves it in doubt that the side is what silence gives.
    in_doubt: bool = False


def _is_a_duty(sentence: str) -> bool:
    """Whether a sentence says that a body has to answer in a time, one that is
    counted or "in time". A next meeting and the end of a year are none."""
    if len(sentence) > MAX_PLAIN:
        return False
    signed = _signed(sentence)
    return (
        _IS_DUTY.fullmatch(signed) is not None
        and _TO_ANSWER.search(signed) is not None
        and _has_a_time(sentence)
        and not any(map(_COMPLETE.search, _things(sentence)))
    )


def _has_a_time(duty: str) -> bool:
    """Whether the time of a duty is one that a silence can be held to."""
    return _FAR_END.search(duty) is None and bool(_times(duty) or _IN_TIME.search(duty))


def _plainly_said(
    sentence: str, signed: str, found: re.Match[str], side: Meaning, *, after_duty: bool
) -> _Said:
    """What a plain sentence says, and what of it is in doubt."""
    group = found.lastgroup
    in_doubt = _LESS_SURE.search(signed) is not None or (
        _AFTER_THAT.match(sentence) is not None and not after_duty
    )
    if group is None:
        return _Said(sentence, side, in_doubt=in_doubt)
    silent, start, end = found[group], found.start(group), found.end(group)
    things = _things(sentence)
    # A duty before it names who "it" is, and not whose reply "no reply" is.
    of_a_body = "<body>" in silent or (
        after_duty and _IT_DOES_NOT.match(silent) is not None
    )
    named = (
        of_a_body
        or _NOT_ANSWERED.search(silent) is not None
        or (_IF_NOT_DONE.match(silent) is not None and "<thing>" in signed)
    )
    result = signed[:start] if group == "last" else signed[end:]
    other: Meaning = "denied" if side == "approved" else "approved"
    in_doubt = (
        in_doubt
        # "Approved within 60 days" where nobody answers in 30.
        or bool(_HAS_TIME.search(silent) and _HAS_TIME.search(result))
        or bool(_VERB_OF[side].search(silent) and not _VERB_OF[other].search(silent))
        # "If a request is not answered, the plans are denied": the request may be one
        # that the body made of the owner.
        or (
            not of_a_body
            and (
                len(set(map(_heads, things))) > 1
                or _is_anothers(things, result, comes_first=group == "last")
            )
        )
        # A complete request is a condition: one that is not complete is left out.
        or any(map(_COMPLETE.search, things))
        # The duty in the sentence itself.
        or (
            _IS_DUTY.search(signed) is not None
            and (len(_bodies(sentence)) > 1 or not _has_a_time(sentence))
        )
    )
    return _Said(sentence, side, True, named, in_doubt)


def _said_by(sentence: str, before: str) -> _Said:
    """What a sentence says, with the one that stands before it."""
    if len(sentence) > MAX_PLAIN:
        return _Said(sentence)
    signed = _signed(sentence)
    after_duty = _is_a_duty(before) and _same_body(before, sentence)
    for side, plain in _PLAIN.items():
        if found := plain.fullmatch(signed):
            return _plainly_said(sentence, signed, found, side, after_duty=after_duty)
    for side, leans in _LEANS.items():
        if (
            leans.fullmatch(signed)
            and after_duty
            and "<thing>" in signed + _signed(before)
        ):
            in_doubt = (
                _LESS_SURE.search(signed) is not None
                or _FAR_END.search(sentence) is not None
                or any(map(_COMPLETE.search, _things(sentence)))
            )
            return _Said(sentence, side, True, True, in_doubt)
    return _Said(sentence)


def _said(read: _Quotation) -> list[_Said]:
    """What each sentence of a text says."""
    sentences = read.sentences()
    return [
        _said_by(sentence, before)
        for before, sentence in zip(["", *sentences], sentences, strict=False)
    ]


def _one_side(said: list[_Said]) -> Meaning:
    """The side that plain sentences agree on, whatever stands beside them."""
    sides = {one.side for one in said if one.side is not None}
    return sides.pop() if len(sides) == 1 else "other"


def _meaning(read: _Quotation) -> Meaning:
    """What the plain sentences of a text say, whatever stands beside them."""
    return _one_side(_said(read))


def _is_beside(sentence: str, meaning: Meaning) -> bool:
    """Whether a sentence that is not plain is one of those that leave the
    meaning as it is."""
    return (
        len(sentence) <= MAX_PLAIN
        and _SAID_BESIDE[meaning].fullmatch(_signed(sentence)) is not None
    )


def _read(quotation: str) -> _Quotation:
    """A quotation with the ends of its sentences that are sure."""
    text = one_spaced(quotation)
    ends = sorted(sentence_bounds(text)[1])
    return _Quotation(text, [end for end in ends if not _may_go_on(text, end)])


def _whole_meaning(said: list[_Said]) -> Meaning:
    """What a text says, with each of its sentences looked at."""
    meaning = _one_side(said)
    if meaning == "other":
        return meaning
    if any(one.in_doubt or one.of_silence and not one.names_who for one in said):
        return "other"
    # The body's duty to answer may stand before the result. After it, or as another
    # body's, it says that somebody still has to decide.
    counted = [one.sentence for one in said if one.side]
    first = next(at for at, one in enumerate(said) if one.side)
    for at, one in enumerate(said):
        if one.side or _is_beside(one.sentence, meaning):
            continue
        if at > first or not _is_a_duty(one.sentence):
            return "other"
        counted.append(one.sentence)
    if len(counted) > 1 and not _same_body(*counted):
        return "other"
    # Two times that differ: which of them is it?
    times = [
        time
        for one in said
        if one.side or _IS_DUTY.fullmatch(_signed(one.sentence))
        for time in _times(one.sentence)
    ]
    return meaning if len(set(times)) < 2 else "other"


def silence_meaning(quotation: str) -> Meaning:
    """What a quotation says becomes of a request nobody answers in time.

    A side is said only where a sentence of it is plain, that is made of the
    parts above and of nothing else: "if the committee does not respond within
    30 days, the request is deemed approved". It has to be the silence of a
    body, or of nobody on the request itself: "silence counts as consent" does
    not say whose. Each other sentence has to be plain too, or one of the few
    that are known to change nothing, or before it the same body's duty to
    answer. Two sides, two times or two bodies that differ make it `other`.

    A full stop does not always end a sentence: "deemed approved by Hale Inc.
    only if the owner asks again". Where one may not, the sentence is taken to
    go on.

    Most true sections are lost, since most hold a sentence that is not known,
    and so is a sentence that leans on another section, as "after that month it
    is denied". A person then reads them. The rule is kept, since a wrong
    meaning costs more than a missing one. To add a wording, write it among the
    parts, and none that can hold a word of another meaning.

    What is not seen is what another section, or the heading, says: that all
    this is of a copy of the records, or holds for paint alone. A plain "it is
    deemed approved" is read as it stands, though it does not say of what."""
    return _whole_meaning(_said(_read(quotation)))


def silence_meaning_in(quotation: str, body: str) -> Meaning:
    """What a quotation says of silence where it stands in its section's body.

    `stands_in` takes the dot of an abbreviation for an end, so a quotation can
    stop at "deemed approved by Hale Inc.", and a sentence beside it can take
    it back. So one sentence of the quotation has to say by itself that nobody
    answered and what comes of it, and the whole section has to say the same."""
    said = _said(_read(body))
    of_silence = {one.sentence for one in said if one.of_silence}
    if stands_in(quotation, body) and any(
        sentence in of_silence for sentence in _read(quotation).sentences()
    ):
        return _whole_meaning(said)
    return "other"
