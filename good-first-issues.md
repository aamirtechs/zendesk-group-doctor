# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Add a private group filter

Title: Let teams audit private groups on their own

Description: Add a `--private-only` flag that audits only
the groups marked private, so a team can review its VIP
and internal groups without wading through the public
ones. The summary counts, the per-group health table,
and the agent summary then cover only private groups,
and the duplicate-name, agent-in-many-groups, and
agent-in-no-group checks only consider those groups.
The no-default-group check still looks at the whole
export, because the default group is usually public,
and a run with no private groups at all reports 0
groups with no findings.

Difficulty: Easy

Acceptance criteria: with `--private-only` the sample
report covers 1 group, G-125, with 0 findings; with
`--private-only` on the clean file it covers 1 group,
C-204, with 0 findings; a test covers the filter;
README documents the flag.

## 2. Export the dead group ids to a file

Title: Write the dead group ids to a file

Description: Add a `--dead-out` flag that writes the ids
of the zero-agent, no-active-agent, idle, never-ticketed,
and duplicate-name groups, one per line, to a file, so
the list can go straight into a Zendesk cleanup ticket.
The text report is unchanged. No-description,
stale-group, agent-in-no-group, and bad-data findings
do not contribute ids, because those groups may be
fixable rather than dead.

Difficulty: Easy

Acceptance criteria: with `--dead-out dead.txt` the file
contains G-103, G-104, G-105, G-107, G-117, and G-123
for the sample file, one id per line in id order; the
file is empty for the clean file; a test checks the
file contents.

## 3. Report the busiest group in the summary counts

Title: Print the busiest group on the summary line

Description: The agent summary already names the
busiest group, but only as a line inside that section.
Add the same fact to the one-line summary counts, as
`busiest group: G-101 (Support Team) with 42 open
tickets`, so a support lead sees the worst case without
scrolling. When no group has a known open ticket count,
the extra part is omitted.

Difficulty: Easy

Acceptance criteria: the line appears for the sample
file naming G-101, Support Team, with 42 open tickets;
it is absent for a file with no known ticket counts;
JSON output is unchanged; a test checks both cases.

## 4. Flag groups whose agents list is out of sync

Title: Warn when the agents list is shorter than the agent count

Description: The agent-count-mismatch error already
fires when the agents list and the agent count disagree,
but only when the list is present. Add a
`no-agents-list` warning for groups with at least one
agent and an empty agents column, because the export
then cannot say who those agents are. A group with
zero agents does not count, because an empty list is
correct there, and a group with no agents column at all
is skipped, because the export never carried the list.

Difficulty: Easy

Acceptance criteria: the sample counts are unchanged,
because no sample group has agents and an empty agents
list; a test builds its own CSV with one such group and
checks the warning fires, one with zero agents and an
empty list where it does not fire, and one with no
agents column where it is skipped; the clean file is
unchanged; README documents the check.
