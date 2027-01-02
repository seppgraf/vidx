from tools import dashboard
from tools.dashboard import build, merge, read_open_points, read_report

REPORT = """<testsuites><testsuite>
<testcase classname="tests.test_units" name="test_a"><properties>
<property name="req" value="REQ-MOV-01"/><property name="req" value="REQ-MOV-02"/></properties></testcase>
<testcase classname="tests.sil.test_baseline" name="test_b[&lt;x&gt;]"><properties>
<property name="req" value="REQ-MOV-02"/></properties><failure message="no"/></testcase>
<testcase classname="tests.sil.test_known_deviations" name="test_c">
<skipped type="pytest.xfail" message="DEV-02"/></testcase>
<testcase classname="tests.test_units" name="test_d"><skipped type="pytest.skip" message="why"/></testcase>
</testsuite></testsuites>"""


def read(tmp_path):
    (tmp_path / "python-3.13.xml").write_text(REPORT)
    return read_report(tmp_path / "python-3.13.xml")


def test_report_gives_level_status_and_requirements(tmp_path):
    assert [(t.name, t.level, t.status, t.reason, t.requirements) for t in read(tmp_path)] == [
        ("test_a", "Unit", "Passed", "", ["REQ-MOV-01", "REQ-MOV-02"]),
        ("test_b[<x>]", "SIL", "Failed", "", ["REQ-MOV-02"]),
        ("test_c", "SIL", "Expected failure", "DEV-02", []),
        ("test_d", "Unit", "Skipped", "why", []),
    ]


def test_a_failure_in_one_environment_counts(tmp_path):
    (tmp_path / "python-3.11.xml").write_text(REPORT.replace(
        "</properties></testcase>", '</properties><failure message="no"/></testcase>', 1))
    reports = [read(tmp_path), read_report(tmp_path / "python-3.11.xml")]
    for order in (reports, reports[::-1]):
        tests = {t.name: t for t in merge(order)}
        assert len(tests) == 4
        assert (tests["test_a"].status, tests["test_a"].environments) == ("Failed", ["python-3.11"])


def test_equal_names_in_different_files_stay_separate(tmp_path):
    (tmp_path / "local.xml").write_text(REPORT.replace(
        '"tests.test_units" name="test_d"', '"tests.test_other" name="test_a"'))
    tests = merge([read_report(tmp_path / "local.xml")])
    assert [(t.module, t.status) for t in tests if t.name == "test_a"] == [
        ("tests.test_units", "Passed"), ("tests.test_other", "Skipped")]


def test_open_points_are_sorted_and_done_ones_left_out(tmp_path):
    (tmp_path / "lop.md").write_text(
        "| Id | Point | Priority | Status |\n| --- | --- | --- | --- |\n"
        "| LOP-01 | Later. | Low | Open |\n| LOP-02 | Over. | High | Done in #3 |\n"
        "| LOP-03 | Now. | High | Open |\n")
    assert read_open_points(tmp_path / "lop.md") == [("LOP-03", "Now.", "High"), ("LOP-01", "Later.", "Low")]


def test_one_failed_test_breaks_the_requirement_and_text_is_escaped(tmp_path):
    requirements = {"REQ-MOV-01": "Uses `a < b`, see [x](y.md).", "REQ-MOV-02": "B", "REQ-MOV-03": "C"}
    page = build(read(tmp_path), requirements, [("LOP-01", "<script>", "High")], "now")
    assert "1 failed, 1 skipped" in page
    assert "Uses <code>a &lt; b</code>, see x." in page
    assert "test_b[&lt;x&gt;]" in page and "<script>" not in page
    details = page.split("<h2>All requirements")[1].splitlines()
    rows = {line.split("</td>")[0].split("<td>")[-1]: line for line in details if "REQ-MOV" in line}
    assert "Passed" in rows["REQ-MOV-01"]
    assert "Failed" in rows["REQ-MOV-02"]
    assert "No test" in rows["REQ-MOV-03"]


def test_planned_requirements_are_left_out(tmp_path, monkeypatch):
    (tmp_path / "specs").mkdir()
    (tmp_path / "docs").mkdir()
    (tmp_path / "reports").mkdir()
    (tmp_path / "docs" / "open-points.md").write_text("")
    (tmp_path / "specs" / "a.md").write_text("Status: Planned\n\n| REQ-NEW-01 | Flies. | Unit |\n")
    (tmp_path / "specs" / "b.md").write_text("Status: approved\n\n| REQ-MOV-01 | Moves. | Unit |\n")
    monkeypatch.setattr(dashboard, "ROOT", tmp_path)
    monkeypatch.setattr("sys.argv", ["dashboard.py", str(tmp_path / "reports"), str(tmp_path / "out.html")])
    dashboard.main()
    page = (tmp_path / "out.html").read_text()
    assert "REQ-MOV-01" in page
    assert "REQ-NEW-01" not in page
