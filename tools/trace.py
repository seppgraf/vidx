"""Match requirement ids in specs/ with the tests that claim to verify them.

Prints a Markdown report. Fails on duplicate requirements and unknown ids;
with --strict also when a requirement has no test. Requirements in a spec with
"Status: Planned" are not implemented yet, so they need no test. As soon as one of
them has a test, --strict demands that the status is changed.
"""

import argparse
import ast
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFINITION = re.compile(r"^\| (REQ-[A-Z]+-\d{2}) \| (.+?) \|", re.MULTILINE)
PLANNED = re.compile(r"^Status: Planned\b", re.MULTILINE)


def read_requirements(folder: Path) -> tuple[dict[str, str], list[str]]:
    requirements: dict[str, str] = {}
    errors = []
    for path in sorted(folder.glob("*.md")):
        for req, text in DEFINITION.findall(path.read_text(encoding="utf-8")):
            if req in requirements:
                errors.append(f"{req} is defined more than once")
            requirements[req] = text
    return requirements, errors


def read_planned(folder: Path) -> set[str]:
    """Ids of the requirements in specs that are not implemented yet."""
    texts = [path.read_text(encoding="utf-8") for path in folder.glob("*.md")]
    return {req for text in texts if PLANNED.search(text) for req, _ in DEFINITION.findall(text)}


def read_tests(root: Path) -> dict[str, list[str]]:
    """Requirement id -> names of the test functions marked with it."""
    tests = defaultdict(list)
    for path in sorted([*root.glob("test_*.py"), *root.glob("tests/**/test_*.py")]):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.FunctionDef):
                continue
            # Walking also finds marks on single parameter sets: pytest.param(..., marks=...).
            calls = [n for d in node.decorator_list for n in ast.walk(d) if isinstance(n, ast.Call)]
            for call in calls:
                if ast.unparse(call.func) == "pytest.mark.req":
                    for arg in call.args:
                        tests[ast.literal_eval(arg)].append(node.name)
    return dict(tests)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="fail when a requirement has no test")
    args = parser.parse_args()

    requirements, errors = read_requirements(ROOT / "specs")
    tests = read_tests(ROOT)
    errors += [f"{req} is used by {', '.join(tests[req])} but not defined in specs/"
               for req in sorted(tests.keys() - requirements.keys())]
    planned = read_planned(ROOT / "specs")
    missing = [req for req in requirements if req not in tests and req not in planned]
    if args.strict:
        errors += [f"{req} has no test" for req in missing]
        errors += [f"{req} has a test, but its spec still has the status Planned"
                   for req in sorted(planned & tests.keys())]

    print("## Requirement coverage\n")
    due = len(requirements) - len(planned)
    print(f"{due - len(missing)} of {due} requirements have a test. {len(planned)} more are planned.\n")
    print("| Requirement | Behaviour | Tests |\n| --- | --- | --- |")
    for req, text in requirements.items():
        names = ", ".join(f"`{name}`" for name in tests.get(req, []))
        names = names or ("planned" if req in planned else "none")
        print(f"| {req} | {text} | {names} |")
    for error in errors:
        print(f"error: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
