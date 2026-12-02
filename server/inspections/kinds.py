"""The six kinds of rule an inspection holds a home to: the three of
docs/specs/m4-7-1-inspections.md and the three of
docs/specs/m4-7-3-three-more-kinds.md.

A kind says what a rule is about and states no rule. The rule is the
section a rule line cites, in that association's own wording.

Weeds are those of a home's walk and driveway: grass and weeds in the yard
are the lawn's.
"""

LAWN = "lawn"
TRASH_CONTAINERS = "trash_containers"
VEHICLES = "vehicles"
WEEDS = "weeds"
MILDEW = "mildew"
MAILBOX = "mailbox"

# In the order every list of the kinds has. A kind is added by a migration
# that writes the list out, and in every place that writes it.
RULE_KINDS = (LAWN, TRASH_CONTAINERS, VEHICLES, WEEDS, MILDEW, MAILBOX)

# What a notice says it is about, after the word "about". No page writes
# these: a page shows a letter as it was made.
ABOUT = {
    LAWN: "the lawn",
    TRASH_CONTAINERS: "trash containers",
    VEHICLES: "vehicles",
    WEEDS: "weeds",
    MILDEW: "mildew",
    MAILBOX: "the mailbox",
}
