"""The three kinds of rule an inspection holds a home to
(docs/specs/m4-7-1-inspections.md).

A kind says what a rule is about and states no rule. The rule is the
section a rule line cites, in that association's own wording.
"""

LAWN = "lawn"
TRASH_CONTAINERS = "trash_containers"
VEHICLES = "vehicles"

# In the order every list of the kinds has.
RULE_KINDS = (LAWN, TRASH_CONTAINERS, VEHICLES)

# What a notice says it is about, after the word "about". No page writes
# these: a page shows a letter as it was made.
ABOUT = {
    LAWN: "the lawn",
    TRASH_CONTAINERS: "trash containers",
    VEHICLES: "vehicles",
}
