# zendesk-group-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/zendesk-group-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/zendesk-group-doctor/issues)

A zero-dependency Python CLI that audits a Zendesk
groups CSV export for the group sprawl that quietly
breaks support routing: groups with zero agents, groups
with agents but zero active agents, groups with no
tickets in 90 days, groups with exactly one active
agent (a single point of failure), duplicate group names
ignoring case and separators, groups with no
description, no group marked as the default group,
agents in no group at all (via an optional agents file),
agents in more than 5 groups, groups not updated in 365
days, plus bad data such as malformed rows, invalid
dates and counts, and duplicate group ids.

Zendesk says more than 80,000 companies use it, and
BuiltWith counts 284,793 live websites running Zendesk,
so the audience is large. Audit guides tell admins to
review groups quarterly and delete groups with no
agents or no tickets, and configuration audit checklists
flag unused groups, overlapping groups, groups with a
single agent, and groups with no default. Zendesk caps
groups at 2,000, so sprawl is a real constraint, and the
groups list inside the paid Admin Center has no audit
view, so the documented method is a manual review of
the list, and config hygiene lives in paid tools such
as Salto and Configly, so no free offline CLI audits a
groups export for dead, idle, duplicated, and
single-agent groups.

## Install

Requires Python 3.9 or newer. No dependencies beyond the
standard library.

```bash
pip install zendesk-group-doctor
```

Or run it straight from the source checkout:

```bash
python3 zendesk_group_doctor.py examples/sample.csv --agents-file examples/agents.txt --as-of 2026-12-06
```

## Input format

A CSV export with a header row, one row per group.
Columns used: `group_id` (or `group`, `id`),
`group_name`, `description`, `agent_count`,
`active_agent_count`, `open_ticket_count`,
`default_group`, `private`, `agents`,
`last_ticket_date`, `created_at`, and `updated_at`.
Extra columns are ignored, so a full groups export
works as-is. A UTF-8 BOM header is handled. Only
`group_id` is required; the other columns are
optional, and the checks that need a missing column
are skipped.

`group_name` also accepts `name` or `title`;
`description` also accepts `desc`; `agent_count` also
accepts `agents_count` or `agent_total`;
`active_agent_count` also accepts `active_agents`;
`open_ticket_count` also accepts `open_tickets`,
`tickets`, or `ticket_count`; `default_group` also
accepts `is_default` or `default`; `private` also
accepts `is_private`; `agents` also accepts
`agent_list`, `members`, or `agent_names`;
`last_ticket_date` also accepts `last_ticket` or
`last_ticket_at`; `created_at` also accepts `created`
or `created_date`; `updated_at` also accepts `updated`
or `updated_date`.

The `default_group` and `private` flags accept true,
false, yes, no, 1, 0, active, and inactive
(case-insensitive). An empty flag defaults to false.
Agent counts and open ticket counts accept whole
numbers with optional thousands commas.

The `agents` column holds semicolon-separated agent
names, for example:

```
Maya Chen;Omar Haddad
```

### Agents file

One optional plain text file, one name per line
(blank lines and `#` comments skipped), powers the
checks that need outside knowledge. Without it those
checks are skipped, not failed:

* `--agents-file`: the agents that currently exist, so
  an agent in the file but in no group is reported, an
  agent in more groups than `--max-groups` is reported,
  and an agent listed in a group but missing from the
  file is reported as an unknown agent. Agent names are
  compared case-insensitively.

```txt
# Agents that currently exist in Zendesk
Maya Chen
Omar Haddad
Priya Nair
Tom Reed
```

Dates accept ISO 8601 with or without a timezone
(`2026-12-01`, `2026-12-01T09:30:00Z`), plus
day/month/year and month/day/year forms. A date with no
timezone is read as UTC.

## What it checks

Errors, the ones that mean a dead, duplicated,
misconfigured, or badly recorded group:

* `zero-agents`: the group has 0 agents, so no one can
  work its tickets.
* `no-active-agents`: the group has agents but 0 active
  agents, so no one can work its tickets.
* `duplicate-group-name`: the group has the same
  normalized name as another group, so the two groups
  are the same group under two names. One finding per
  later group, naming the group it duplicates.
* `no-default-group`: no group in the export is marked
  as the default group, so new tickets have no default
  group to land in. One finding for the whole export.
* `agent-in-no-group`: an agent in the agents file is in
  no group, so the agent receives no tickets. One
  finding per agent.
* `unknown-agent`: an agent listed in a group is not in
  the agents file, so the agent may no longer exist.
  One finding per unknown agent per group.
* `agent-count-mismatch`: the agent count disagrees with
  the number of names in the agents list, so the export
  disagrees with itself.
* `no-agents-list`: the group has at least one agent but
  the agents list is empty, so the export cannot say
  who the agents are. Fires only when the agents column
  is present in the export; skipped when there is no
  agents column at all, and when the group has zero agents
  (an empty list is correct there).
* `active-agents-exceed-total`: the active agent count is
  above the total agent count, so the counts cannot
  both be right.
* `duplicate-group-id`: the same group id twice in the
  export, so the group was exported twice.
* `malformed-row`: a row with the wrong number of
  fields. The row is skipped and reported, never a
  crash.
* `empty-name`: a row with no group name. The row is
  skipped and reported.
* `invalid-timestamp`: a last ticket, created, or updated
  date that matches no known format. The row is still
  audited on the fields that did parse.
* `future-timestamp`: a last ticket, created, or updated
  date after `--as-of` (default now).
* `invalid-count`: an agent count, active agent count,
  or open ticket count that is not a valid non-negative
  whole number.
* `invalid-flag`: a default group or private flag that is
  not true, false, yes, no, 1, 0, active, or inactive.
  A bad default flag is treated as not the default
  group; a bad private flag is treated as not private.

Warnings, patterns worth investigating:

* `idle-group`: the group had its last ticket more than
  `--idle-days` (default 90) ago.
* `never-ticketed`: the group has no last ticket date at
  all, so it may never have received a ticket. The
  warning only fires when the export has a last ticket
  column, the field is blank, and the group has at
  least one agent.
* `single-active-agent`: the group has exactly 1 active
  agent, so that agent is a single point of failure.
* `agent-in-many-groups`: an agent is in more than
  `--max-groups` (default 5) groups, so the agent is
  spread too thin. One finding per agent, attributed
  to the first group (in file order) that contains the
  agent.
* `no-description`: the group has no description, so
  agents cannot tell what it is for.
* `stale-group`: the group was last updated more than
  `--stale-days` (default 365) ago.

The summary reports total groups, default and private
counts, total findings, errors, and warnings, with
per-check counts, a per-group health table ranked
riskiest first (score 10 per error, 3 per warning;
HIGH 20+, MEDIUM 6+), and an agent summary with the
total agents, total active agents, total open tickets,
distinct agents, agents in no group, agents in too
many groups, the largest group by agents, and the
busiest group by open tickets.

## Usage

```bash
python3 zendesk_group_doctor.py examples/sample.csv --agents-file examples/agents.txt --as-of 2026-12-06
```

Captured output:

```
ERROR [invalid-count] G-110: agent_count 'abc' is not a valid non-negative whole number
ERROR [future-timestamp] G-111: last_ticket_date 2027-01-15 00:00 is after the as-of date 2026-12-06 00:00
ERROR [invalid-timestamp] G-112: last_ticket_date 'not a date' is not a readable date
ERROR [duplicate-group-id] G-101: group id appears more than once in the export, so the group was exported twice
ERROR [malformed-row] row 15: row has 3 fields but the header has 12, so the row was skipped
ERROR [empty-name] G-115: row has no group name, so the row was skipped
ERROR [invalid-flag] G-124: default_group flag 'maybe' is not true, false, yes, no, 1, 0, active, or inactive, so the group was treated as not the default group
ERROR [zero-agents] G-103: group has 0 agents, so no one can work its tickets
ERROR [no-active-agents] G-104: group has 2 agents but 0 active agents, so no one can work its tickets
WARNING [idle-group] G-105: group had its last ticket 2026-08-01, more than 90 days before the audit date
ERROR [unknown-agent] G-105: agent 'Alex Rivera' is in this group but not in the agents file, so the agent may no longer exist
WARNING [single-active-agent] G-106: group has exactly 1 active agent, so that agent is a single point of failure
WARNING [no-description] G-108: group has no description, so agents cannot tell what it is for
WARNING [stale-group] G-109: group was last updated 2025-06-01, more than 365 days before the audit date
WARNING [idle-group] G-117: group had its last ticket 2026-09-06, more than 90 days before the audit date
WARNING [stale-group] G-119: group was last updated 2025-12-05, more than 365 days before the audit date
ERROR [agent-count-mismatch] G-121: agent_count is 3 but the agents list has 2 names, so the export disagrees with itself
ERROR [active-agents-exceed-total] G-122: active_agent_count is 3 but agent_count is only 2, so the counts cannot both be right
WARNING [never-ticketed] G-123: group has no last ticket date, so it may never have received a ticket
ERROR [duplicate-group-name] G-107: group name 'support-team' duplicates group G-101, so the two groups are the same group under two names
ERROR [agent-in-no-group] agents: agent 'Sam Ortiz' is in the agents file but in no group, so the agent receives no tickets
WARNING [agent-in-many-groups] G-101: agent 'Priya Nair' is in 6 groups (G-101, G-102, G-107, G-108, G-109, G-118), more than the limit of 5, so the agent is spread too thin
ERROR [no-default-group] groups: no group is marked as the default group, so new tickets have no default group to land in

Groups: 23, default: 0, private: 1, findings: 23, errors: 15, warnings: 8, busiest group: G-101 (Support Team) with 42 open tickets
Zero agents: 1, no active agents: 1, idle: 2, never ticketed: 1, single active agent: 1, duplicate names: 1, no description: 1, no default group: 1, agents in no group: 1, agents in many groups: 1, stale: 2, unknown agents: 1

Per-group health table (riskiest first):
group    name                     agents active tickets last ticket errors warnings score risk
G-105    Idle group                    2      2       3 2026-08-01      1        1    13 MEDIUM
G-101    Support Team Copy             2      2       5 2026-12-05      1        0    10 MEDIUM
G-103    Empty group                   0      0       0 2026-12-05      1        0    10 MEDIUM
G-104    No active agents              2      0       5 2026-12-03      1        0    10 MEDIUM
G-107    support-team                  2      2       7 2026-12-05      1        0    10 MEDIUM
G-110    Bad count group               -      2       4 2026-12-01      1        0    10 MEDIUM
G-111    Future date group             2      2       8 2027-01-15      1        0    10 MEDIUM
G-112    Bad date group                2      2       8 never           1        0    10 MEDIUM
G-121    Count mismatch group          3      2       6 2026-12-05      1        0    10 MEDIUM
G-122    Active exceeds total          2      3       6 2026-12-05      1        0    10 MEDIUM
G-124    Bad flag group                2      2       6 2026-12-05      1        0    10 MEDIUM
G-101    Support Team                  5      5      42 2026-12-05      0        1     3 LOW
G-106    One person show               1      1       9 2026-12-05      0        1     3 LOW
G-108    No description                3      3      11 2026-12-05      0        1     3 LOW
G-109    Stale group                   2      2       6 2026-12-02      0        1     3 LOW
G-117    Boundary idle 91 days         2      2       6 2026-09-06      0        1     3 LOW
G-119    Boundary stale 366 days       2      2       6 2026-12-05      0        1     3 LOW
G-123    Never ticketed group          2      2       0 never           0        1     3 LOW
G-102    Billing                       4      4      18 2026-12-04      0        0     0 LOW
G-116    Boundary idle exactly 90      2      2       6 2026-09-07      0        0     0 LOW
G-118    Boundary stale exactly 3      2      2       6 2026-12-05      0        0     0 LOW
G-120    Two active agents             2      2       6 2026-12-05      0        0     0 LOW
G-125    Private group                 2      2       6 2026-12-05      0        0     0 LOW

Agent summary:
Total agents across groups: 48
Total active agents across groups: 48
Total open tickets across groups: 180
Distinct agents: 15
Agents in no group: 1
Agents in too many groups: 1
Largest group: G-101 (Support Team) with 5 agents
Busiest group: G-101 (Support Team) with 42 open tickets
```

The sample has 25 rows; the malformed row 15 and the
row with no name are skipped, so 23 groups are audited.
The headline numbers are 23 findings, 15 errors and 8
warnings, with 1 group with zero agents, 1 group with
no active agents, 2 idle groups, 1 never-ticketed
group, 1 single-active-agent group, 1 duplicate name,
1 group with no description, 1 missing default group,
1 agent in no group, 1 agent in too many groups, 2
stale groups, and 1 unknown agent. The worst case is
G-105, which is idle and lists Alex Rivera, an agent
who is not in the agents file. G-107 duplicates G-101
under a different spelling, "support-team" against
"Support Team". Priya Nair is in 6 groups, one over the
limit, while Tom Reed is in exactly 5 and passes.
G-101, Support Team, holds 42 of the 180 open tickets
across all groups. The boundaries all behave as
documented: G-116, last ticket exactly 90 days before
the audit date, passes, G-117, 91 days, fails, G-118,
updated exactly 365 days before the audit date,
passes, G-119, 366 days, fails, and G-120 with 2 active
agents passes while G-106 with 1 warns. The two G-101
rows are two export rows sharing one group id, scored
separately by source line.

Use it as a CI gate: `--check` exits 1 when any error is
found, and 0 otherwise. On the sample above it exits 1:

```bash
python3 zendesk_group_doctor.py examples/sample.csv --agents-file examples/agents.txt --as-of 2026-12-06 --check
```

On `examples/clean.csv`, five clean groups, it exits 0:

```
Groups: 5, default: 1, private: 1, findings: 0, errors: 0, warnings: 0, busiest group: C-201 (Support Team) with 42 open tickets
Zero agents: 0, no active agents: 0, idle: 0, never ticketed: 0, single active agent: 0, duplicate names: 0, no description: 0, no default group: 0, agents in no group: 0, agents in many groups: 0, stale: 0, unknown agents: 0

Per-group health table (riskiest first):
group    name                     agents active tickets last ticket errors warnings score risk
C-201    Support Team                  5      5      42 2026-12-05      0        0     0 LOW
C-202    Billing                       3      3      18 2026-12-04      0        0     0 LOW
C-203    Sales                         2      2       9 2026-12-03      0        0     0 LOW
C-204    VIP support                   2      2      14 2026-12-05      0        0     0 LOW
C-205    Refunds                       2      2       7 2026-12-02      0        0     0 LOW

Agent summary:
Total agents across groups: 14
Total active agents across groups: 14
Total open tickets across groups: 90
Distinct agents: 10
Largest group: C-201 (Support Team) with 5 agents
Busiest group: C-201 (Support Team) with 42 open tickets

All groups clean.
```

The clean file also passes at the default "now" (checked
2026-12-06); the `--as-of` date in the commands above
pins the run so the output stays reproducible. The clean
and warnings-only files are run without `--agents-file`,
because `examples/agents.txt` is the sample roster:
running them with it would flag the sample-only agents
as in no group.

With `--strict`, `--check` also fails on warnings.
`examples/warnings-only.csv` has one idle group, one
single-active-agent group, and one stale group, so it
passes `--check` (exit 0) and fails
`--check --strict` (exit 1), with 3 findings, 0 errors,
and 3 warnings:

```
WARNING [idle-group] W-301: group had its last ticket 2026-05-01, more than 90 days before the audit date
WARNING [single-active-agent] W-302: group has exactly 1 active agent, so that agent is a single point of failure
WARNING [stale-group] W-303: group was last updated 2025-06-01, more than 365 days before the audit date

Groups: 3, default: 1, private: 0, findings: 3, errors: 0, warnings: 3, busiest group: W-302 (One person queue) with 6 open tickets
Zero agents: 0, no active agents: 0, idle: 1, never ticketed: 0, single active agent: 1, duplicate names: 0, no description: 0, no default group: 0, agents in no group: 0, agents in many groups: 0, stale: 1, unknown agents: 0

Per-group health table (riskiest first):
group    name                     agents active tickets last ticket errors warnings score risk
W-301    Idle queue                    2      2       4 2026-05-01      0        1     3 LOW
W-302    One person queue              1      1       6 2026-12-05      0        1     3 LOW
W-303    Stale queue                   2      2       5 2026-12-05      0        1     3 LOW

Agent summary:
Total agents across groups: 5
Total active agents across groups: 5
Total open tickets across groups: 15
Distinct agents: 3
Largest group: W-301 (Idle queue) with 2 agents
Busiest group: W-302 (One person queue) with 6 open tickets
```

Without the agents file the agent checks are skipped,
not failed, so the same sample run gives 20 findings,
13 errors, and 7 warnings, with 0 agents in no group,
0 agents in many groups, and 0 unknown agents:

```bash
python3 zendesk_group_doctor.py examples/sample.csv --as-of 2026-12-06
```

With a shorter idle window the idle warnings grow:

```bash
python3 zendesk_group_doctor.py examples/sample.csv --agents-file examples/agents.txt --as-of 2026-12-06 --idle-days 30
```

That run gives 24 findings, 15 errors, and 9 warnings,
with 3 idle groups instead of 2: G-116, last ticket
2026-09-07, joins the list, while G-102, last ticket
2026-12-04, still passes, because 2 days is inside the
30-day window. With a smaller group limit the
many-groups warnings grow:

```bash
python3 zendesk_group_doctor.py examples/sample.csv --agents-file examples/agents.txt --as-of 2026-12-06 --max-groups 2
```

That run gives 31 findings, 15 errors, and 16 warnings,
with 9 agents in many groups instead of 1, while Maya
Chen, Lena Ortiz, and Dana Cole, each in exactly 2
groups, still pass, because 2 is the limit.

You can also pipe a CSV in on stdin instead of passing
a file:

```bash
cat groups.csv | python3 zendesk_group_doctor.py -
```

`--json` emits the summary, the per-group health table,
and the findings as JSON, and `--out` writes the report
to a file. The start of the JSON output for the sample
run looks like this:

```json
{
  "groups": 23,
  "default_groups": 0,
  "private_groups": 1,
  "findings": [
    {
      "group": "G-110",
      "check": "invalid-count",
      "severity": "error",
      "message": "agent_count 'abc' is not a valid non-negative whole number"
    },
    {
      "group": "G-111",
      "check": "future-timestamp",
      "severity": "error",
      "message": "last_ticket_date 2027-01-15 00:00 is after the as-of date 2026-12-06 00:00"
    },
    {
      "group": "G-112",
      "check": "invalid-timestamp",
      "severity": "error",
      "message": "last_ticket_date 'not a date' is not a readable date"
    },
    {
      "group": "G-101",
      "check": "duplicate-group-id",
      "severity": "error",
      "message": "group id appears more than once in the export, so the group was exported twice"
    },
```

## Options

| Flag | Meaning |
| --- | --- |
| `--idle-days` | A group with no tickets for more than this many days is idle (default: 90) |
| `--stale-days` | A group not updated for more than this many days is stale (default: 365) |
| `--max-groups` | An agent in more groups than this is spread too thin (default: 5) |
| `--agents-file` | Text file listing the agents that currently exist, one per line |
| `--as-of` | Date to compare last ticket and updated dates against, for example 2026-12-06 (default: now) |
| `--json` | Emit JSON instead of text |
| `--check` | Exit 1 if any error is found |
| `--strict` | With --check, also exit 1 on warnings |
| `--out` | Write the report to a file |

## Edge cases

* A row with too many or too few fields is a malformed-row
  error and is skipped; the rest of the file is still
  audited.
* A row with no group name is an empty-name error and
  is skipped.
* A bad date is an invalid-timestamp error, and the row
  is still audited on the fields that did parse, so one
  bad date never hides the other problems on the group.
  A bad date never also produces a never-ticketed
  warning: that warning only fires when the last ticket
  field is blank.
* A bad count is an invalid-count error, and the row is
  still audited; the count is then unknown, so the
  group is skipped by the checks that need it, including
  the agent-count-mismatch check.
* Boundary rules are inclusive: a last ticket date
  exactly `--idle-days` before the audit date passes,
  one day more fails; an updated date exactly
  `--stale-days` before the audit date passes, one day
  more fails; an agent in exactly `--max-groups` groups
  passes, one more warns; a group with exactly 1 active
  agent warns, while 2 passes.
* Duplicate means the same normalized group name.
  Normalization lowercases and drops every character
  that is not a letter or digit, so `Support Team`,
  `support-team`, `SUPPORT_TEAM`, and `Support.Team`
  are all the same name, while `Support Team` and
  `Support Team Copy` are different names.
* The default-group check is export-wide: one error
  when no group in the export is marked as the default
  group. It is skipped when the export has no default
  group column. The agent-in-no-group check is also
  export-wide: one error per agent in the agents file
  but in no group. Both are attributed to `groups` or
  `agents` rather than to one group, so they do not
  raise any single group's score in the health table.
* The agent-in-many-groups warning is attributed to the
  first group (in file order) that contains the agent,
  and names the agent, the group count, and every group
  id the agent belongs to.
* The never-ticketed warning only fires when the export
  has a last ticket column, the field is blank, and the
  group has at least one agent. A group with zero agents
  gets no never-ticketed warning, because an empty
  group is already reported by the zero-agents error.
* The single-active-agent warning fires when the active
  agent count is exactly 1, whether the group has 1
  agent or many. A group with 0 active agents gets the
  no-active-agents error instead, not this warning.
* The agent-count-mismatch error only fires when the
  agents list is present and the agent count parsed, so
  a group with no agents column or an invalid count is
  not also flagged for a mismatch.
* The unknown-agent error compares agent names
  case-insensitively against the agents file, and fires
  once per unknown agent per group.
* Groups carry no active or inactive flag in the export
  format, so unlike views there is no inactive
  exemption: every check applies to every group.
* Findings are attributed to groups by source line in
  the per-group health table, so two rows sharing one
  group id are scored separately.
* A blank line in the file is skipped silently. A group
  name longer than 24 characters is truncated in the
  health table.
* `--as-of` makes runs reproducible: without it, the
  future-timestamp check compares against the current
  time.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

105 tests, all passing: timestamp, count, flag,
semicolon-list, and group name parsing, header aliases
and BOM handling, duplicate group ids, malformed rows,
empty names, invalid and future timestamps, invalid
counts, invalid flags, zero-agent and no-active-agent
groups, single-active-agent boundaries including the
exactly 1 and exactly 2 cases, agent-count mismatch,
no-agents-list, and active-exceeds-total checks, idle boundaries at
exactly 90 and 91 days, never-ticketed including the
invalid-date and missing-column cases, stale boundaries
at exactly 365 and 366 days, duplicate group names
including case, separator, underscore, and dot variants,
no-description groups, the no-default-group check
including the missing-column case, the agents file
including agent-in-no-group, unknown-agent, and
agent-in-many-groups boundaries at exactly 5 and 6
groups plus the `--max-groups` option, summary counts
and the per-group health table including risk levels
and attribution by source line, text and JSON output,
`--check` and `--strict` exit codes, stdin input,
`--out` file output, and bad flag values, plus
end-to-end runs of all three example files and the
boundary rows in the sample. The same 105 tests pass
under pytest.

## License

MIT. See [LICENSE](LICENSE).
