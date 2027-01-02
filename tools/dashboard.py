"""Build the dashboard, one static HTML page, from JUnit reports, specs/ and docs/open-points.md.

    uv run pytest --junitxml=reports/local.xml
    uv run python tools/dashboard.py reports site/index.html

Each report is named after the environment it comes from. A test counts as its worst result in any of them.
"""

import argparse
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # so that the script also runs as a file

from tools.trace import read_planned, read_requirements  # noqa: E402

POINT = re.compile(r"^\| (LOP-\d+) \| (.+) \| (High|Medium|Low) \| (.+) \|$", re.MULTILINE)
PRIORITIES = ["High", "Medium", "Low"]
LEVELS = ["Unit", "SIL"]
AREAS = {"INP": "Input", "STA": "Shared state", "MOV": "Pan and tilt", "ZOM": "Zoom", "LGT": "Light",
         "DMX": "DMX output", "SYS": "Start", "STP": "Safe stop", "WPT": "Waypoints",
         "WPP": "Waypoint programming", "WPF": "Route file"}
# Status -> (CSS class, symbol). The symbol keeps the meaning without colour.
WORST_FIRST = ["Failed", "Skipped", "Expected failure", "Passed"]
STATUS = {"Passed": ("good", "✓"), "Failed": ("bad", "✕"), "No test": ("bad", "–"),
          "Skipped": ("warn", "!"), "Expected failure": ("warn", "!")}


@dataclass
class Test:
    name: str
    module: str
    level: str
    status: str
    reason: str
    requirements: list[str]
    environments: list[str]  # where it had this status


def read_report(path: Path) -> list[Test]:
    tests = []
    for case in ET.parse(path).getroot().iter("testcase"):
        status, reason = "Passed", ""
        skipped = case.find("skipped")
        if case.find("failure") is not None or case.find("error") is not None:
            status = "Failed"
        elif skipped is not None:
            status = "Expected failure" if skipped.get("type") == "pytest.xfail" else "Skipped"
            reason = skipped.get("message", "")
        module = case.get("classname", "")
        level = "SIL" if module.startswith("tests.sil.") else "Unit"
        requirements = [p.get("value", "") for p in case.iter("property") if p.get("name") == "req"]
        tests.append(Test(case.get("name", ""), module, level, status, reason, requirements, [path.stem]))
    return tests


def merge(reports: list[list[Test]]) -> list[Test]:
    """One entry per test, with its worst result in any environment."""
    merged: dict[tuple[str, str], Test] = {}
    for test in (test for report in reports for test in report):
        key = (test.module, test.name)
        known = merged.get(key)
        if known is None or WORST_FIRST.index(test.status) < WORST_FIRST.index(known.status):
            merged[key] = test
        elif test.status == known.status:
            known.environments += test.environments
    return list(merged.values())


def requirement_status(tests: list[Test]) -> str:
    """The worst status of its tests, because one failure is enough to break a requirement."""
    found = {test.status for test in tests}
    return next((s for s in WORST_FIRST if s in found), "No test")


def read_open_points(path: Path) -> list[tuple[str, str, str]]:
    """Id, text and priority of every point that is not done, highest priority first."""
    points = [(i, text, priority) for i, text, priority, status
              in POINT.findall(path.read_text(encoding="utf-8")) if not status.startswith("Done")]
    return sorted(points, key=lambda point: PRIORITIES.index(point[2]))


def text(markdown: str) -> str:
    """Escape one line of Markdown. Keeps code marks and the text of links."""
    plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", markdown)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", escape(plain))


def badge(status: str) -> str:
    css, symbol = STATUS[status]
    return f'<span class="badge {css}"><span aria-hidden="true">{symbol}</span> {status}</span>'


def table(headers: list[str], rows: list[list[str]]) -> str:
    head = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>\n" for row in rows)
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead>\n<tbody>{body}</tbody></table></div>'


def tile(label: str, value: str, note: str, status: str = "") -> str:
    return (f'<div class="tile"><div class="label">{label}</div><div class="value">{value}</div>'
            f'<div class="note">{badge(status) + " " if status else ""}{note}</div></div>')


def build(tests: list[Test], requirements: dict[str, str], points: list[tuple[str, str, str]],
          source: str) -> str:
    by_requirement = {req: [t for t in tests if req in t.requirements] for req in requirements}
    status = {req: requirement_status(found) for req, found in by_requirement.items()}
    count = Counter(test.status for test in tests)
    verified = sum(s == "Passed" for s in status.values())
    priorities = Counter(priority for _, _, priority in points)
    failed = [test for test in tests if test.status == "Failed"]
    weaknesses = [test for test in tests if test.status == "Expected failure"]

    tests_ok = bool(tests) and not failed and not count["Skipped"]
    tiles = [
        tile("Tests passed", f"{count['Passed']} of {len(tests) - len(weaknesses)}",
             f"{count['Failed']} failed, {count['Skipped']} skipped", "Passed" if tests_ok else "Failed"),
        tile("Requirements verified", f"{verified} of {len(requirements)}",
             "all tests of the requirement pass", "Passed" if verified == len(requirements) else "Failed"),
        tile("Known weaknesses with a test", str(len({t.reason for t in weaknesses})),
             f"shown by {len(weaknesses)} tests that are expected to fail"),
        tile("Open points", str(len(points)), ", ".join(f"{priorities[p]} {p.lower()}" for p in PRIORITIES)),
    ]

    areas = []
    for area in dict.fromkeys(req.split("-")[1] for req in requirements):
        members = [req for req in requirements if req.split("-")[1] == area]
        levels = [sum(any(t.level == level for t in by_requirement[r]) for r in members) for level in LEVELS]
        areas.append([f"{AREAS[area]} ({area})" if area in AREAS else area, str(len(members)),
                      str(sum(status[r] == "Passed" for r in members)),
                      *map(str, levels)])

    details = [[req, text(requirements[req]), badge(status[req]),
                ", ".join(level for level in LEVELS if any(t.level == level for t in by_requirement[req])),
                str(len(by_requirement[req]))] for req in requirements]

    sections = []
    if failed:
        sections.append("<h2>Failed tests</h2>" + table(
            ["Test", "Level", "Requirements", "Failed in"],
            [[escape(t.name), t.level, ", ".join(t.requirements), escape(", ".join(t.environments))]
             for t in failed]))
    sections += [
        "<h2>Requirements by area</h2>" + table(
            ["Area", "Requirements", "Verified", "With unit test", "With SIL test"], areas),
        "<h2>Open points</h2>" + table(
            ["Id", "Point", "Priority"], [[i, text(t), p] for i, t, p in points]),
        "<h2>Known weaknesses with a test</h2>"
        "<p>Each test describes the wanted behaviour that VIDX does not have yet. "
        "The DEV ids are explained in <code>specs/001-baseline.md</code>.</p>" + table(
            ["Id", "Test", "Level"], [[escape(t.reason), escape(t.name), t.level] for t in weaknesses]),
        "<h2>All requirements</h2>" + table(
            ["Id", "Behaviour", "Status", "Tested at", "Tests"], details),
    ]
    return PAGE.format(source=source, tiles="\n".join(tiles), sections="\n".join(sections))


PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>VIDX dashboard</title>
<style>
:root {{ color-scheme: light dark; --surface: #ffffff; --ink: #191919; --muted: #666666; --line: #dddddd;
  --good: #0aac23; --warn: #fbb315; --bad: #dc3c3d; }}
@media (prefers-color-scheme: dark) {{
  :root {{ --surface: #191919; --ink: #efefef; --muted: #9c9c9c; --line: #3a3a3a; }} }}
body {{ margin: 0 auto; max-width: 1100px; padding: 24px 16px 64px; background: var(--surface);
  color: var(--ink); font: 16px/1.5 system-ui, sans-serif; }}
h1 {{ margin: 0; font-size: 28px; }}
h2 {{ margin: 40px 0 8px; font-size: 20px; }}
a {{ color: inherit; }}
.source, .label, .note {{ color: var(--muted); font-size: 14px; }}
.tiles {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px;
  margin-top: 24px; }}
.tile {{ border: 1px solid var(--line); border-radius: 8px; padding: 16px; }}
.value {{ font-size: 32px; font-weight: 600; line-height: 1.3; }}
.scroll {{ overflow-x: auto; }}
table {{ border-collapse: collapse; width: 100%; font-size: 14px; }}
th, td {{ border-bottom: 1px solid var(--line); padding: 8px 12px 8px 0; text-align: left;
  vertical-align: top; }}
th {{ color: var(--muted); font-weight: 500; white-space: nowrap; }}
td:first-child, .badge {{ white-space: nowrap; }}
.badge {{ color: var(--ink); }}
.badge span {{ display: inline-block; width: 18px; border-radius: 9px; text-align: center;
  font-size: 12px; line-height: 18px; color: #ffffff; }}
.good span {{ background: var(--good); }}
.warn span {{ background: var(--warn); color: #0b0b0b; }}
.bad span {{ background: var(--bad); }}
</style>
</head>
<body>
<h1>VIDX dashboard</h1>
<div class="source">{source}</div>
<div class="tiles">
{tiles}
</div>
{sections}
</body>
</html>
"""


def describe_source(environments: list[str], result: str) -> str:
    """Result and environments of the checks and, on GitHub, links to the commit and the run."""
    line = (f"{badge('Passed' if result == 'success' else 'Failed')} All checks including lint and types, "
            f"tests in {escape(', '.join(environments)) or 'no environment'}<br>") if result else ""
    line += f"Generated {datetime.now(UTC):%Y-%m-%d %H:%M} UTC"
    env = os.environ
    if "GITHUB_RUN_ID" in env:
        url = escape(f"{env['GITHUB_SERVER_URL']}/{env['GITHUB_REPOSITORY']}")
        sha = escape(env["GITHUB_SHA"])
        line += (f' from commit <a href="{url}/commit/{sha}">{sha[:7]}</a>'
                 f' in <a href="{url}/actions/runs/{escape(env["GITHUB_RUN_ID"])}">this run</a>')
    return line


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("reports", type=Path, help="folder with JUnit reports written by pytest")
    parser.add_argument("output", type=Path, help="HTML file to write")
    parser.add_argument("--result", default="", help="result of all checks, e.g. success")
    args = parser.parse_args()
    requirements, _ = read_requirements(ROOT / "specs")
    for req in read_planned(ROOT / "specs"):  # not implemented yet, so there is nothing to verify
        del requirements[req]
    paths = sorted(args.reports.rglob("*.xml"))
    page = build(merge([read_report(path) for path in paths]), requirements,
                 read_open_points(ROOT / "docs" / "open-points.md"),
                 describe_source([path.stem for path in paths], args.result))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(page, encoding="utf-8")


if __name__ == "__main__":
    main()
