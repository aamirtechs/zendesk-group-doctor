"""Tests for zendesk-group-doctor."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

import zendesk_group_doctor as doctor

AS_OF = datetime(2026, 12, 6, tzinfo=timezone.utc)

HEADER = ("group_id,group_name,description,agent_count,"
          "active_agent_count,open_ticket_count,default_group,"
          "private,agents,last_ticket_date,created_date,"
          "updated_date")

EXAMPLES = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "examples")

AGENTS = {"maya chen": "Maya Chen",
          "omar haddad": "Omar Haddad",
          "priya nair": "Priya Nair",
          "tom reed": "Tom Reed",
          "sara kim": "Sara Kim",
          "james park": "James Park",
          "lena ortiz": "Lena Ortiz",
          "chris evans": "Chris Evans",
          "dana cole": "Dana Cole",
          "ruth hale": "Ruth Hale",
          "nina patel": "Nina Patel",
          "ben carter": "Ben Carter",
          "aisha khan": "Aisha Khan",
          "leo martin": "Leo Martin",
          "sam ortiz": "Sam Ortiz"}


def row(**overrides):
    """Build one CSV row with defaults, overridden as given."""
    values = {
        "group_id": "G-1",
        "group_name": "Test group",
        "description": "A test group",
        "agent_count": "2",
        "active_agent_count": "2",
        "open_ticket_count": "5",
        "default_group": "true",
        "private": "false",
        "agents": "Maya Chen;Omar Haddad",
        "last_ticket_date": "2026-12-05",
        "created_date": "2026-01-10",
        "updated_date": "2026-12-01",
    }
    values.update(overrides)
    fields = HEADER.split(",")
    return ",".join(values[field] for field in fields)


def make_csv(rows):
    """Build CSV text from a list of row strings."""
    return HEADER + "\n" + "\n".join(rows) + "\n"


def run_csv(text, **kwargs):
    """Parse and audit CSV text, returning (groups, findings)."""
    groups, findings = doctor.parse_csv_text(text, AS_OF)
    findings = findings + doctor.audit(groups, AS_OF, **kwargs)
    return groups, findings


def checks(findings, check):
    """Return the findings with one check name."""
    return [item for item in findings if item.check == check]


def has_check(findings, check):
    """Return True when a finding with the check name exists."""
    return any(item.check == check for item in findings)


class TestParseHelpers(unittest.TestCase):
    def test_parse_timestamp_iso(self):
        parsed = doctor.parse_timestamp("2026-12-05")
        self.assertEqual(parsed, datetime(2026, 12, 5,
                                          tzinfo=timezone.utc))

    def test_parse_timestamp_zulu(self):
        parsed = doctor.parse_timestamp("2026-12-05T09:30:00Z")
        self.assertEqual(parsed, datetime(2026, 12, 5, 9, 30,
                                          tzinfo=timezone.utc))

    def test_parse_timestamp_datetime(self):
        parsed = doctor.parse_timestamp("2026-12-05 09:30:00")
        self.assertEqual(parsed, datetime(2026, 12, 5, 9, 30,
                                          tzinfo=timezone.utc))

    def test_parse_timestamp_day_month(self):
        parsed = doctor.parse_timestamp("05/12/2026")
        self.assertEqual(parsed, datetime(2026, 12, 5,
                                          tzinfo=timezone.utc))

    def test_parse_timestamp_invalid(self):
        self.assertIsNone(doctor.parse_timestamp("not a date"))

    def test_parse_timestamp_empty(self):
        self.assertIsNone(doctor.parse_timestamp(""))
        self.assertIsNone(doctor.parse_timestamp(None))

    def test_parse_count_valid(self):
        self.assertEqual(doctor.parse_count("1,234"), (1234, True))

    def test_parse_count_empty(self):
        self.assertEqual(doctor.parse_count(""), (None, True))

    def test_parse_count_negative(self):
        self.assertEqual(doctor.parse_count("-5"), (None, False))

    def test_parse_count_text(self):
        self.assertEqual(doctor.parse_count("abc"), (None, False))

    def test_parse_flag_variants(self):
        self.assertEqual(doctor.parse_flag("yes", False),
                         (True, True))
        self.assertEqual(doctor.parse_flag("0", True),
                         (False, True))
        self.assertEqual(doctor.parse_flag("inactive", True),
                         (False, True))
        self.assertEqual(doctor.parse_flag("", True), (True, True))

    def test_parse_flag_invalid(self):
        self.assertEqual(doctor.parse_flag("maybe", True),
                         (True, False))

    def test_parse_semicolon_list(self):
        self.assertEqual(
            doctor.parse_semicolon_list("Maya Chen; Omar Haddad"),
            ["Maya Chen", "Omar Haddad"])
        self.assertEqual(doctor.parse_semicolon_list(""), [])
        self.assertEqual(doctor.parse_semicolon_list(None), [])
        self.assertEqual(
            doctor.parse_semicolon_list("Maya Chen;;Omar Haddad"),
            ["Maya Chen", "Omar Haddad"])

    def test_normalize_group_name(self):
        self.assertEqual(doctor.normalize_group_name("Support Team"),
                         "supportteam")
        self.assertEqual(doctor.normalize_group_name("support-team"),
                         "supportteam")
        self.assertEqual(doctor.normalize_group_name("SUPPORT_TEAM"),
                         "supportteam")
        self.assertEqual(doctor.normalize_group_name("Support.Team"),
                         "supportteam")
        self.assertEqual(doctor.normalize_group_name("Billing"),
                         "billing")
        self.assertEqual(doctor.normalize_group_name(""),
                         "")


class TestHeaderAndBadData(unittest.TestCase):
    def test_header_aliases(self):
        text = ("id,name,desc,agents_count,active_agents,tickets,"
                "is_default,is_private,members,last_ticket,"
                "created,updated\n"
                "G-1,Test group,A test group,2,2,5,true,false,"
                "Maya Chen;Omar Haddad,2026-12-05,2026-01-10,"
                "2026-12-01\n")
        groups, findings = run_csv(text)
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["id"], "G-1")
        self.assertEqual(groups[0]["name"], "Test group")
        self.assertEqual(groups[0]["agent_count"], 2)
        self.assertEqual(groups[0]["active_agent_count"], 2)
        self.assertEqual(groups[0]["open_ticket_count"], 5)
        self.assertTrue(groups[0]["default_group"])
        self.assertFalse(groups[0]["private"])
        self.assertEqual(groups[0]["agents"],
                         ["Maya Chen", "Omar Haddad"])
        self.assertEqual(findings, [])

    def test_bom_header(self):
        text = "\ufeff" + make_csv([row()])
        groups, findings = run_csv(text)
        self.assertEqual(len(groups), 1)
        self.assertEqual(findings, [])

    def test_missing_id_column(self):
        text = "group_name,description\nTest group,A test group\n"
        with self.assertRaises(ValueError):
            doctor.parse_csv_text(text, AS_OF)

    def test_empty_file(self):
        with self.assertRaises(ValueError):
            doctor.parse_csv_text("", AS_OF)

    def test_extra_columns_ignored(self):
        text = HEADER + ",extra_column\n" + row() + ",ignored\n"
        groups, findings = run_csv(text)
        self.assertEqual(len(groups), 1)
        self.assertEqual(findings, [])

    def test_duplicate_group_id(self):
        text = make_csv([row(),
                         row(group_id="G-1",
                             group_name="Second group")])
        _groups, findings = run_csv(text)
        self.assertEqual(len(checks(findings, "duplicate-group-id")),
                         1)
        self.assertEqual(len(_groups), 2)

    def test_malformed_row(self):
        text = HEADER + "\n" + row() + "\nG-2,Short row\n"
        groups, findings = run_csv(text)
        self.assertEqual(len(groups), 1)
        bad = checks(findings, "malformed-row")
        self.assertEqual(len(bad), 1)
        self.assertIn("2 fields", bad[0].message)

    def test_empty_name(self):
        text = make_csv([row(group_name="")])
        groups, findings = run_csv(text)
        self.assertEqual(groups, [])
        self.assertEqual(len(checks(findings, "empty-name")), 1)

    def test_invalid_timestamp(self):
        text = make_csv([row(last_ticket_date="not a date")])
        _groups, findings = run_csv(text)
        bad = checks(findings, "invalid-timestamp")
        self.assertEqual(len(bad), 1)
        self.assertIn("last_ticket_date", bad[0].message)

    def test_invalid_created_timestamp(self):
        text = make_csv([row(created_date="yesterday")])
        _groups, findings = run_csv(text)
        bad = checks(findings, "invalid-timestamp")
        self.assertEqual(len(bad), 1)
        self.assertIn("created_at", bad[0].message)

    def test_future_timestamp(self):
        text = make_csv([row(last_ticket_date="2027-01-15")])
        _groups, findings = run_csv(text)
        bad = checks(findings, "future-timestamp")
        self.assertEqual(len(bad), 1)
        self.assertIn("2027-01-15", bad[0].message)

    def test_future_updated_timestamp(self):
        text = make_csv([row(updated_date="2027-02-01")])
        _groups, findings = run_csv(text)
        self.assertEqual(len(checks(findings, "future-timestamp")),
                         1)

    def test_invalid_count_agent(self):
        text = make_csv([row(agent_count="abc")])
        _groups, findings = run_csv(text)
        bad = checks(findings, "invalid-count")
        self.assertEqual(len(bad), 1)
        self.assertIn("agent_count", bad[0].message)

    def test_invalid_count_active(self):
        text = make_csv([row(active_agent_count="many")])
        _groups, findings = run_csv(text)
        bad = checks(findings, "invalid-count")
        self.assertEqual(len(bad), 1)
        self.assertIn("active_agent_count", bad[0].message)

    def test_invalid_count_tickets(self):
        text = make_csv([row(open_ticket_count="-3")])
        _groups, findings = run_csv(text)
        bad = checks(findings, "invalid-count")
        self.assertEqual(len(bad), 1)
        self.assertIn("open_ticket_count", bad[0].message)

    def test_invalid_default_flag(self):
        text = make_csv([row(default_group="maybe")])
        groups, findings = run_csv(text)
        bad = checks(findings, "invalid-flag")
        self.assertEqual(len(bad), 1)
        self.assertFalse(groups[0]["default_group"])

    def test_invalid_private_flag(self):
        text = make_csv([row(private="perhaps")])
        groups, findings = run_csv(text)
        bad = checks(findings, "invalid-flag")
        self.assertEqual(len(bad), 1)
        self.assertFalse(groups[0]["private"])

    def test_blank_line_skipped(self):
        text = HEADER + "\n" + row() + "\n\n"
        groups, findings = run_csv(text)
        self.assertEqual(len(groups), 1)
        self.assertEqual(findings, [])


class TestAgentChecks(unittest.TestCase):
    def test_zero_agents(self):
        text = make_csv([row(agent_count="0",
                             active_agent_count="0",
                             open_ticket_count="0",
                             agents="")])
        _groups, findings = run_csv(text)
        self.assertEqual(len(checks(findings, "zero-agents")), 1)
        self.assertEqual(checks(findings, "no-active-agents"), [])

    def test_no_active_agents(self):
        text = make_csv([row(active_agent_count="0")])
        _groups, findings = run_csv(text)
        self.assertEqual(len(checks(findings, "no-active-agents")),
                         1)
        self.assertEqual(checks(findings, "zero-agents"), [])

    def test_single_active_agent_warns(self):
        text = make_csv([row(agent_count="1",
                             active_agent_count="1",
                             agents="Maya Chen")])
        _groups, findings = run_csv(text)
        self.assertEqual(
            len(checks(findings, "single-active-agent")), 1)

    def test_single_active_agent_among_many_warns(self):
        text = make_csv([row(agent_count="5",
                             active_agent_count="1",
                             agents="Maya Chen;Omar Haddad;"
                                    "Priya Nair;Tom Reed;Sara Kim")])
        _groups, findings = run_csv(text)
        self.assertEqual(
            len(checks(findings, "single-active-agent")), 1)

    def test_two_active_agents_pass(self):
        text = make_csv([row()])
        _groups, findings = run_csv(text)
        self.assertEqual(checks(findings, "single-active-agent"),
                         [])

    def test_zero_active_agent_is_not_single(self):
        text = make_csv([row(active_agent_count="0")])
        _groups, findings = run_csv(text)
        self.assertEqual(checks(findings, "single-active-agent"),
                         [])

    def test_agent_count_mismatch(self):
        text = make_csv([row(agent_count="3")])
        _groups, findings = run_csv(text)
        bad = checks(findings, "agent-count-mismatch")
        self.assertEqual(len(bad), 1)
        self.assertIn("3", bad[0].message)
        self.assertIn("2", bad[0].message)

    def test_agent_count_mismatch_skipped_when_count_invalid(self):
        text = make_csv([row(agent_count="abc")])
        _groups, findings = run_csv(text)
        self.assertEqual(checks(findings, "agent-count-mismatch"),
                         [])

    def test_no_agents_list_warns_when_count_positive_and_empty(self):
        text = make_csv([row(agent_count="2", agents="")])
        _groups, findings = run_csv(text)
        bad = checks(findings, "no-agents-list")
        self.assertEqual(len(bad), 1)
        self.assertEqual(bad[0].group, "G-1")
        self.assertEqual(bad[0].severity, "warning")
        self.assertEqual(checks(findings, "agent-count-mismatch"),
                         [])

    def test_no_agents_list_skipped_for_zero_agents(self):
        text = make_csv([row(agent_count="0",
                             active_agent_count="0",
                             open_ticket_count="0", agents="")])
        _groups, findings = run_csv(text)
        self.assertEqual(checks(findings, "no-agents-list"), [])

    def test_no_agents_list_skipped_without_agents_column(self):
        header = ("group_id,group_name,description,agent_count,"
                  "active_agent_count,open_ticket_count,"
                  "default_group,private,last_ticket_date,"
                  "created_date,updated_date")
        text = (header + "\n"
                "G-1,Test group,A test group,2,2,5,true,false,"
                "2026-12-05,2026-01-10,2026-12-01\n")
        _groups, findings = run_csv(text)
        self.assertEqual(checks(findings, "no-agents-list"), [])
        self.assertEqual(checks(findings, "agent-count-mismatch"),
                         [])

    def test_no_agents_list_skipped_when_flag_missing(self):
        text = make_csv([row(agent_count="2", agents="")])
        groups, _findings = doctor.parse_csv_text(text, AS_OF)
        del groups[0]["has_agents_column"]
        findings = doctor.audit(groups, AS_OF)
        self.assertEqual(checks(findings, "no-agents-list"), [])

    def test_active_agents_exceed_total(self):
        text = make_csv([row(agent_count="2",
                             active_agent_count="3")])
        _groups, findings = run_csv(text)
        bad = checks(findings, "active-agents-exceed-total")
        self.assertEqual(len(bad), 1)
        self.assertIn("3", bad[0].message)

    def test_active_equal_total_passes(self):
        text = make_csv([row()])
        _groups, findings = run_csv(text)
        self.assertEqual(
            checks(findings, "active-agents-exceed-total"), [])


class TestIdleAndStale(unittest.TestCase):
    def test_idle_boundary_exactly_90_passes(self):
        text = make_csv([row(last_ticket_date="2026-09-07")])
        _groups, findings = run_csv(text)
        self.assertEqual(checks(findings, "idle-group"), [])

    def test_idle_boundary_91_warns(self):
        text = make_csv([row(last_ticket_date="2026-09-06")])
        _groups, findings = run_csv(text)
        self.assertEqual(len(checks(findings, "idle-group")), 1)

    def test_idle_days_option(self):
        text = make_csv([row(last_ticket_date="2026-11-20")])
        _groups, findings = run_csv(text, idle_days=30)
        self.assertEqual(checks(findings, "idle-group"), [])
        _groups, findings = run_csv(text, idle_days=10)
        self.assertEqual(len(checks(findings, "idle-group")), 1)

    def test_never_ticketed_blank_date(self):
        text = make_csv([row(last_ticket_date="")])
        _groups, findings = run_csv(text)
        self.assertEqual(len(checks(findings, "never-ticketed")),
                         1)
        self.assertEqual(checks(findings, "idle-group"), [])

    def test_never_ticketed_invalid_date_is_not_never(self):
        text = make_csv([row(last_ticket_date="not a date")])
        _groups, findings = run_csv(text)
        self.assertEqual(checks(findings, "never-ticketed"), [])

    def test_never_ticketed_skipped_without_column(self):
        header = ("group_id,group_name,description,agent_count,"
                  "active_agent_count,open_ticket_count,"
                  "default_group,private,agents,created_date,"
                  "updated_date")
        text = (header + "\n"
                "G-1,Test group,A test group,2,2,5,true,false,"
                "Maya Chen;Omar Haddad,2026-01-10,2026-12-01\n")
        _groups, findings = run_csv(text)
        self.assertEqual(checks(findings, "never-ticketed"), [])

    def test_never_ticketed_skipped_for_zero_agent_group(self):
        text = make_csv([row(agent_count="0",
                             active_agent_count="0",
                             open_ticket_count="0", agents="",
                             last_ticket_date="")])
        _groups, findings = run_csv(text)
        self.assertEqual(checks(findings, "never-ticketed"), [])

    def test_stale_boundary_exactly_365_passes(self):
        text = make_csv([row(updated_date="2025-12-06")])
        _groups, findings = run_csv(text)
        self.assertEqual(checks(findings, "stale-group"), [])

    def test_stale_boundary_366_warns(self):
        text = make_csv([row(updated_date="2025-12-05")])
        _groups, findings = run_csv(text)
        self.assertEqual(len(checks(findings, "stale-group")), 1)

    def test_stale_days_option(self):
        text = make_csv([row(updated_date="2026-06-01")])
        _groups, findings = run_csv(text, stale_days=30)
        self.assertEqual(len(checks(findings, "stale-group")), 1)
        _groups, findings = run_csv(text, stale_days=365)
        self.assertEqual(checks(findings, "stale-group"), [])

    def test_stale_skipped_without_updated_date(self):
        text = make_csv([row(updated_date="")])
        _groups, findings = run_csv(text)
        self.assertEqual(checks(findings, "stale-group"), [])


class TestDuplicatesAndDescription(unittest.TestCase):
    def test_duplicate_name_case_variant(self):
        text = make_csv([row(),
                         row(group_id="G-2",
                             group_name="TEST GROUP")])
        _groups, findings = run_csv(text)
        bad = checks(findings, "duplicate-group-name")
        self.assertEqual(len(bad), 1)
        self.assertEqual(bad[0].group, "G-2")
        self.assertIn("G-1", bad[0].message)

    def test_duplicate_name_separator_variant(self):
        text = make_csv([row(),
                         row(group_id="G-2",
                             group_name="test-group")])
        _groups, findings = run_csv(text)
        self.assertEqual(
            len(checks(findings, "duplicate-group-name")), 1)

    def test_duplicate_name_underscore_and_dot_variant(self):
        text = make_csv([row(),
                         row(group_id="G-2",
                             group_name="Test_Group"),
                         row(group_id="G-3",
                             group_name="Test.Group")])
        _groups, findings = run_csv(text)
        self.assertEqual(
            len(checks(findings, "duplicate-group-name")), 2)

    def test_distinct_names_pass(self):
        text = make_csv([row(),
                         row(group_id="G-2",
                             group_name="Billing")])
        _groups, findings = run_csv(text)
        self.assertEqual(checks(findings, "duplicate-group-name"),
                         [])

    def test_no_description(self):
        text = make_csv([row(description="")])
        _groups, findings = run_csv(text)
        self.assertEqual(len(checks(findings, "no-description")),
                         1)

    def test_description_present_passes(self):
        text = make_csv([row()])
        _groups, findings = run_csv(text)
        self.assertEqual(checks(findings, "no-description"), [])


class TestDefaultGroup(unittest.TestCase):
    def test_no_default_group_fires(self):
        text = make_csv([row(default_group="false"),
                         row(group_id="G-2", group_name="Billing",
                             default_group="false")])
        _groups, findings = run_csv(text)
        bad = checks(findings, "no-default-group")
        self.assertEqual(len(bad), 1)
        self.assertEqual(bad[0].group, "groups")

    def test_one_default_group_passes(self):
        text = make_csv([row(),
                         row(group_id="G-2", group_name="Billing",
                             default_group="false")])
        _groups, findings = run_csv(text)
        self.assertEqual(checks(findings, "no-default-group"), [])

    def test_no_default_group_skipped_without_column(self):
        header = ("group_id,group_name,description,agent_count,"
                  "active_agent_count,open_ticket_count,private,"
                  "agents,last_ticket_date,created_date,"
                  "updated_date")
        text = (header + "\n"
                "G-1,Test group,A test group,2,2,5,false,"
                "Maya Chen;Omar Haddad,2026-12-05,2026-01-10,"
                "2026-12-01\n")
        _groups, findings = run_csv(text)
        self.assertEqual(checks(findings, "no-default-group"), [])

    def test_invalid_flag_default_counts_as_not_default(self):
        text = make_csv([row(default_group="maybe")])
        _groups, findings = run_csv(text)
        self.assertEqual(len(checks(findings, "no-default-group")),
                         1)


class TestAgentsFile(unittest.TestCase):
    def test_load_names(self):
        with tempfile.NamedTemporaryFile(
                "w", suffix=".txt", delete=False) as handle:
            handle.write("# comment\n\nMaya Chen\nOMAR HADDAD\n")
            path = handle.name
        try:
            names = doctor.load_names(path)
        finally:
            os.unlink(path)
        self.assertEqual(names, {"maya chen": "Maya Chen",
                                 "omar haddad": "OMAR HADDAD"})

    def test_load_names_missing_file(self):
        with self.assertRaises(ValueError):
            doctor.load_names("/nonexistent/agents.txt")

    def test_agent_in_no_group(self):
        text = make_csv([row()])
        _groups, findings = run_csv(text, agents=AGENTS)
        bad = checks(findings, "agent-in-no-group")
        self.assertEqual(len(bad), 13)
        self.assertTrue(any("Sam Ortiz" in item.message
                            for item in bad))

    def test_agent_in_no_group_skipped_without_file(self):
        text = make_csv([row()])
        _groups, findings = run_csv(text)
        self.assertEqual(checks(findings, "agent-in-no-group"),
                         [])

    def test_agent_in_no_group_case_insensitive(self):
        text = make_csv([row(agents="maya chen;OMAR HADDAD")])
        agents = {"maya chen": "Maya Chen",
                  "omar haddad": "Omar Haddad"}
        _groups, findings = run_csv(text, agents=agents)
        self.assertEqual(checks(findings, "agent-in-no-group"),
                         [])

    def test_unknown_agent(self):
        text = make_csv([row(agents="Maya Chen;Alex Rivera")])
        _groups, findings = run_csv(text, agents=AGENTS)
        bad = checks(findings, "unknown-agent")
        self.assertEqual(len(bad), 1)
        self.assertIn("Alex Rivera", bad[0].message)

    def test_unknown_agent_skipped_without_file(self):
        text = make_csv([row(agents="Maya Chen;Alex Rivera")])
        _groups, findings = run_csv(text)
        self.assertEqual(checks(findings, "unknown-agent"), [])

    def test_unknown_agent_once_per_agent(self):
        text = make_csv([row(agents="Alex Rivera;Alex Rivera")])
        _groups, findings = run_csv(text, agents=AGENTS)
        self.assertEqual(len(checks(findings, "unknown-agent")),
                         1)

    def test_agent_in_many_groups_six_warns(self):
        rows = []
        for index in range(6):
            rows.append(row(group_id="G-%d" % (index + 1),
                            group_name="Group %d" % (index + 1),
                            agents="Priya Nair;Maya Chen"))
        text = make_csv(rows)
        _groups, findings = run_csv(text, agents=AGENTS)
        bad = checks(findings, "agent-in-many-groups")
        self.assertEqual(len(bad), 2)
        names = [item.message for item in bad]
        self.assertTrue(any("Priya Nair" in message
                            for message in names))
        self.assertTrue(any("Maya Chen" in message
                            for message in names))
        priya = [item for item in bad
                 if "Priya Nair" in item.message][0]
        self.assertIn("6 groups", priya.message)
        self.assertEqual(priya.group, "G-1")

    def test_agent_in_five_groups_passes(self):
        rows = []
        for index in range(5):
            rows.append(row(group_id="G-%d" % (index + 1),
                            group_name="Group %d" % (index + 1),
                            agents="Priya Nair;Maya Chen"))
        text = make_csv(rows)
        _groups, findings = run_csv(text, agents=AGENTS)
        self.assertEqual(checks(findings, "agent-in-many-groups"),
                         [])

    def test_max_groups_option(self):
        rows = []
        for index in range(3):
            rows.append(row(group_id="G-%d" % (index + 1),
                            group_name="Group %d" % (index + 1),
                            agents="Priya Nair;Maya Chen"))
        text = make_csv(rows)
        _groups, findings = run_csv(text, agents=AGENTS,
                                    max_groups=2)
        self.assertEqual(
            len(checks(findings, "agent-in-many-groups")), 2)
        _groups, findings = run_csv(text, agents=AGENTS,
                                    max_groups=5)
        self.assertEqual(checks(findings, "agent-in-many-groups"),
                         [])

    def test_agent_in_many_groups_lists_groups(self):
        rows = []
        for index in range(6):
            rows.append(row(group_id="G-%d" % (index + 1),
                            group_name="Group %d" % (index + 1),
                            agents="Priya Nair;Maya Chen"))
        text = make_csv(rows)
        _groups, findings = run_csv(text, agents=AGENTS)
        bad = checks(findings, "agent-in-many-groups")
        self.assertIn("G-1, G-2, G-3, G-4, G-5, G-6",
                      bad[0].message)

    def test_agent_in_many_groups_skipped_without_file(self):
        rows = []
        for index in range(6):
            rows.append(row(group_id="G-%d" % (index + 1),
                            group_name="Group %d" % (index + 1),
                            agents="Priya Nair;Maya Chen"))
        text = make_csv(rows)
        _groups, findings = run_csv(text)
        self.assertEqual(checks(findings, "agent-in-many-groups"),
                         [])


class TestSummaryAndOutput(unittest.TestCase):
    def test_summary_counts(self):
        text = make_csv([row(),
                         row(group_id="G-2", group_name="Empty",
                             agent_count="0",
                             active_agent_count="0",
                             open_ticket_count="0", agents="",
                             default_group="false",
                             private="true")])
        groups, findings = run_csv(text)
        summary = doctor.summarize(groups, findings, AS_OF)
        self.assertEqual(summary["groups"], 2)
        self.assertEqual(summary["default_groups"], 1)
        self.assertEqual(summary["private_groups"], 1)
        self.assertEqual(summary["errors"], 1)
        self.assertEqual(summary["warnings"], 0)
        self.assertEqual(summary["zero_agents"], 1)
        self.assertEqual(summary["total_agents"], 2)
        self.assertEqual(summary["total_active_agents"], 2)
        self.assertEqual(summary["total_open_tickets"], 5)
        self.assertEqual(summary["distinct_agents"], 2)
        self.assertEqual(summary["largest_group"]["group"], "G-1")
        self.assertEqual(summary["busiest_group"]["group"], "G-1")

    def test_risk_levels(self):
        text = make_csv([row(group_id="G-1",
                             agent_count="0",
                             active_agent_count="0",
                             open_ticket_count="0",
                             agents="Maya Chen")])
        groups, findings = run_csv(text)
        summary = doctor.summarize(groups, findings, AS_OF)
        entry = summary["per_group"][0]
        self.assertEqual(entry["errors"], 2)
        self.assertEqual(entry["score"], 20)
        self.assertEqual(entry["risk"], "HIGH")

    def test_risk_medium(self):
        text = make_csv([row(agent_count="0",
                             active_agent_count="0",
                             open_ticket_count="0", agents="")])
        groups, findings = run_csv(text)
        summary = doctor.summarize(groups, findings, AS_OF)
        entry = summary["per_group"][0]
        self.assertEqual(entry["score"], 10)
        self.assertEqual(entry["risk"], "MEDIUM")

    def test_per_group_sorted_riskiest_first(self):
        text = make_csv([row(),
                         row(group_id="G-2", group_name="Empty",
                             agent_count="0",
                             active_agent_count="0",
                             open_ticket_count="0", agents="",
                             default_group="false")])
        groups, findings = run_csv(text)
        summary = doctor.summarize(groups, findings, AS_OF)
        self.assertEqual(summary["per_group"][0]["group"], "G-2")
        self.assertEqual(summary["per_group"][1]["group"], "G-1")

    def test_text_output_clean(self):
        text = make_csv([row()])
        groups, findings = run_csv(text)
        summary = doctor.summarize(groups, findings, AS_OF)
        report = doctor.render_text(groups, findings, summary)
        self.assertIn("Groups: 1, default: 1, private: 0, "
                      "findings: 0, errors: 0, warnings: 0, "
                      "busiest group: G-1 (Test group) with 5 "
                      "open tickets",
                      report)
        self.assertIn("All groups clean.", report)

    def test_summary_line_busiest_group_present_and_absent(self):
        text = make_csv([row(group_id="G-101",
                             group_name="Support Team",
                             open_ticket_count="42")])
        groups, findings = run_csv(text)
        summary = doctor.summarize(groups, findings, AS_OF)
        report = doctor.render_text(groups, findings, summary)
        self.assertIn("Groups: 1, default: 1, private: 0, "
                      "findings: 0, errors: 0, warnings: 0, "
                      "busiest group: G-101 (Support Team) with "
                      "42 open tickets",
                      report)

        text = make_csv([row(open_ticket_count="")])
        groups, findings = run_csv(text)
        summary = doctor.summarize(groups, findings, AS_OF)
        report = doctor.render_text(groups, findings, summary)
        self.assertIn("Groups: 1, default: 1, private: 0, "
                      "findings: 0, errors: 0, warnings: 0\n",
                      report)
        self.assertNotIn("busiest group:", report)

    def test_json_output(self):
        text = make_csv([row(agent_count="0",
                             active_agent_count="0",
                             open_ticket_count="0", agents="")])
        groups, findings = run_csv(text)
        summary = doctor.summarize(groups, findings, AS_OF)
        report = json.loads(doctor.render_json(groups, findings,
                                               summary))
        self.assertEqual(report["groups"], 1)
        self.assertEqual(report["errors"], 1)
        self.assertEqual(report["findings"][0]["check"],
                         "zero-agents")
        self.assertEqual(report["findings"][0]["group"], "G-1")

    def test_finding_str(self):
        finding = doctor.Finding("G-1", "zero-agents", "error",
                                 "group has 0 agents")
        self.assertEqual(str(finding),
                         "ERROR [zero-agents] G-1: "
                         "group has 0 agents")

    def test_global_findings_not_in_per_group_table(self):
        text = make_csv([row(default_group="false")])
        groups, findings = run_csv(text)
        summary = doctor.summarize(groups, findings, AS_OF)
        self.assertEqual(summary["no_default_group"], 1)
        self.assertEqual(summary["per_group"][0]["errors"], 0)


class TestCli(unittest.TestCase):
    def run_main(self, argv, stdin_text=None):
        """Run main with argv, capturing stdout."""
        stdout = io.StringIO()
        old_stdin = sys.stdin
        if stdin_text is not None:
            sys.stdin = io.StringIO(stdin_text)
        try:
            with contextlib.redirect_stdout(stdout):
                code = doctor.main(argv)
        finally:
            sys.stdin = old_stdin
        return code, stdout.getvalue()

    def test_check_exits_1_on_error(self):
        path = os.path.join(EXAMPLES, "sample.csv")
        code, _output = self.run_main(
            [path, "--agents-file",
             os.path.join(EXAMPLES, "agents.txt"),
             "--as-of", "2026-12-06", "--check"])
        self.assertEqual(code, 1)

    def test_check_exits_0_on_clean(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        code, _output = self.run_main(
            [path, "--as-of", "2026-12-06", "--check"])
        self.assertEqual(code, 0)

    def test_strict_exits_1_on_warnings(self):
        path = os.path.join(EXAMPLES, "warnings-only.csv")
        code, _output = self.run_main(
            [path, "--as-of", "2026-12-06", "--check"])
        self.assertEqual(code, 0)
        code, _output = self.run_main(
            [path, "--as-of", "2026-12-06", "--check", "--strict"])
        self.assertEqual(code, 1)

    def test_json_flag(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        code, output = self.run_main(
            [path, "--as-of", "2026-12-06", "--json"])
        self.assertEqual(code, 0)
        report = json.loads(output)
        self.assertEqual(report["groups"], 5)
        self.assertEqual(report["findings"], [])

    def test_out_flag(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        with tempfile.NamedTemporaryFile(
                "w", suffix=".txt", delete=False) as handle:
            out_path = handle.name
        try:
            code, output = self.run_main(
                [path, "--as-of", "2026-12-06", "--out", out_path])
            self.assertEqual(code, 0)
            self.assertEqual(output, "")
            with open(out_path, encoding="utf-8") as handle:
                self.assertIn("All groups clean.",
                              handle.read())
        finally:
            os.unlink(out_path)

    def test_stdin_input(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        code, output = self.run_main(["-", "--as-of", "2026-12-06"],
                                     stdin_text=text)
        self.assertEqual(code, 0)
        self.assertIn("Groups: 5", output)

    def test_missing_file_exits_2(self):
        code, _output = self.run_main(["/nonexistent/groups.csv"])
        self.assertEqual(code, 2)

    def test_bad_as_of_exits_2(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        code, _output = self.run_main([path, "--as-of", "notdate"])
        self.assertEqual(code, 2)

    def test_negative_idle_days_exits_2(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        code, _output = self.run_main([path, "--idle-days", "-1"])
        self.assertEqual(code, 2)

    def test_negative_stale_days_exits_2(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        code, _output = self.run_main([path, "--stale-days", "-1"])
        self.assertEqual(code, 2)

    def test_negative_max_groups_exits_2(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        code, _output = self.run_main([path, "--max-groups", "-1"])
        self.assertEqual(code, 2)

    def test_missing_agents_file_exits_2(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        code, _output = self.run_main(
            [path, "--agents-file", "/nonexistent/agents.txt"])
        self.assertEqual(code, 2)


class TestExamples(unittest.TestCase):
    def test_sample_with_agents_file(self):
        path = os.path.join(EXAMPLES, "sample.csv")
        groups, findings = doctor.parse_csv(
            path, AS_OF)
        findings = findings + doctor.audit(
            groups, AS_OF, agents=doctor.load_names(
                os.path.join(EXAMPLES, "agents.txt")))
        summary = doctor.summarize(groups, findings, AS_OF,
                                   agents=doctor.load_names(
                                       os.path.join(
                                           EXAMPLES,
                                           "agents.txt")))
        self.assertEqual(len(groups), 23)
        self.assertEqual(len(findings), 23)
        self.assertEqual(summary["errors"], 15)
        self.assertEqual(summary["warnings"], 8)
        self.assertEqual(summary["zero_agents"], 1)
        self.assertEqual(summary["no_active_agents"], 1)
        self.assertEqual(summary["idle"], 2)
        self.assertEqual(summary["never_ticketed"], 1)
        self.assertEqual(summary["single_active_agent"], 1)
        self.assertEqual(summary["duplicate_names"], 1)
        self.assertEqual(summary["no_description"], 1)
        self.assertEqual(summary["no_default_group"], 1)
        self.assertEqual(summary["agents_in_no_group"], 1)
        self.assertEqual(summary["agents_in_many_groups"], 1)
        self.assertEqual(summary["stale"], 2)
        self.assertEqual(summary["unknown_agents"], 1)
        self.assertEqual(summary["total_agents"], 48)
        self.assertEqual(summary["total_open_tickets"], 180)
        self.assertEqual(summary["distinct_agents"], 15)

    def test_sample_without_agents_file(self):
        path = os.path.join(EXAMPLES, "sample.csv")
        groups, findings = doctor.parse_csv(path, AS_OF)
        findings = findings + doctor.audit(groups, AS_OF)
        summary = doctor.summarize(groups, findings, AS_OF)
        self.assertEqual(len(groups), 23)
        self.assertEqual(len(findings), 20)
        self.assertEqual(summary["errors"], 13)
        self.assertEqual(summary["warnings"], 7)
        self.assertEqual(summary["agents_in_no_group"], 0)
        self.assertEqual(summary["agents_in_many_groups"], 0)
        self.assertEqual(summary["unknown_agents"], 0)

    def test_sample_boundaries(self):
        path = os.path.join(EXAMPLES, "sample.csv")
        groups, findings = doctor.parse_csv(path, AS_OF)
        findings = findings + doctor.audit(groups, AS_OF)
        by_group = {}
        for group in groups:
            by_group.setdefault(group["id"], []).append(group)
        idle = [item for item in findings
                if item.check == "idle-group"]
        self.assertEqual(
            sorted(item.group for item in idle),
            ["G-105", "G-117"])
        stale = [item for item in findings
                 if item.check == "stale-group"]
        self.assertEqual(
            sorted(item.group for item in stale),
            ["G-109", "G-119"])
        single = [item for item in findings
                  if item.check == "single-active-agent"]
        self.assertEqual([item.group for item in single],
                         ["G-106"])

    def test_clean(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        groups, findings = doctor.parse_csv(path, AS_OF)
        findings = findings + doctor.audit(groups, AS_OF)
        self.assertEqual(len(groups), 5)
        self.assertEqual(findings, [])

    def test_warnings_only(self):
        path = os.path.join(EXAMPLES, "warnings-only.csv")
        groups, findings = doctor.parse_csv(path, AS_OF)
        findings = findings + doctor.audit(groups, AS_OF)
        summary = doctor.summarize(groups, findings, AS_OF)
        self.assertEqual(len(groups), 3)
        self.assertEqual(len(findings), 3)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["warnings"], 3)
        self.assertEqual(summary["idle"], 1)
        self.assertEqual(summary["single_active_agent"], 1)
        self.assertEqual(summary["stale"], 1)


if __name__ == "__main__":
    unittest.main()
