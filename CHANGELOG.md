# Changelog

## 1.0.0 - 2026-12-07

Initial release.

* Zendesk groups audit over a groups CSV export: groups
  with zero agents, groups with agents but zero active
  agents, groups with no tickets in 90 days, groups with
  exactly one active agent (a single point of failure),
  duplicate group names ignoring case and separators,
  groups with no description, no group marked as the
  default group, agents in no group at all (via an
  optional --agents-file), agents in more than 5 groups,
  groups not updated in 365 days, plus bad data such as
  malformed rows, invalid dates and counts, and
  duplicate group ids.
* Agents format: semicolon-separated agent names in the
  agents column, for example "Maya Chen;Omar Haddad".
  The agents file (--agents-file) lists the agents that
  currently exist, one name per line, blank lines and
  # comments skipped. An agent in the file but in no
  group is reported, an agent in more groups than
  --max-groups (default 5) is reported, and an agent
  listed in a group but missing from the file is
  reported as an unknown agent. Without the file those
  three checks are skipped, not failed.
* Name normalization drops case and every separator, so
  "Support Team", "support-team", "SUPPORT_TEAM", and
  "Support.Team" all count as the same name. One finding
  per later group, naming the group it duplicates.
* The default-group check is export-wide: one error when
  no group in the export is marked as the default group.
  It is skipped when the export has no default group
  column. The agent-in-no-group check is also
  export-wide: one error per agent in the file but in no
  group. Both are attributed to "groups" or "agents"
  rather than to one group, so they do not raise any
  single group's score in the health table.
* The agent-in-many-groups warning is attributed to the
  first group (in file order) that contains the agent,
  and names the agent, the group count, and every group
  id the agent belongs to.
* The never-ticketed warning fires only when the last
  ticket field is blank. A last ticket date that could
  not be parsed gets an invalid-timestamp error instead,
  so one bad date never also looks like a group that was
  never ticketed. It also skips groups with zero agents
  and exports with no last ticket column.
* Data quality checks: duplicate group ids, malformed
  rows, empty group names, invalid or future timestamps,
  invalid counts, invalid flags, agent counts that
  disagree with the agents list, and active agent counts
  above the total agent count.
* Per-group health table ranked riskiest first, with
  errors, warnings, and a risk score (10 per error, 3
  per warning; HIGH 20+, MEDIUM 6+), counts by default
  and private groups, and an agent summary with the
  total agents, total active agents, total open tickets,
  distinct agents, agents in no group, agents in too
  many groups, the largest group by agents, and the
  busiest group by open tickets. Findings are attributed
  to groups by source line, so two rows sharing one
  group id are scored separately.
* Boundary rules are inclusive: a last ticket date
  exactly --idle-days before the audit date passes, one
  day more fails; an updated date exactly --stale-days
  before the audit date passes, one day more fails; an
  agent in exactly --max-groups groups passes, one more
  warns; a group with exactly 1 active agent warns,
  while 2 passes.
* Defensive timestamp parsing (ISO 8601 with or without
  a timezone, plus common day/month/year forms); a bad
  row is reported as a finding and never crashes the
  run. UTF-8 BOM headers and extra columns handled.
  A CSV can be read from a file or from stdin with "-".
* Findings carry a group id, a check name, a severity
  (error or warning), and a message; errors and warnings
  are counted in the summary.
* Text and --json output, --out file output, --idle-days,
  --stale-days, --max-groups, --agents-file, and --as-of
  thresholds, and a --check CI gate that exits 1 on
  errors (and on warnings with --strict).
* Zero dependencies, Python 3.9 or newer.
