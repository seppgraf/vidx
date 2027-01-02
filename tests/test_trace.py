from tools import trace
from tools.trace import read_planned, read_requirements, read_tests


def test_requirements_are_read_and_duplicates_reported(tmp_path):
    (tmp_path / "a.md").write_text("| REQ-MOV-01 | Moves. | Unit |\n| REQ-AREA-NN | Template. | Unit |\n")
    (tmp_path / "b.md").write_text("| REQ-MOV-01 | Moves again. | Unit |\n")
    requirements, errors = read_requirements(tmp_path)
    assert list(requirements) == ["REQ-MOV-01"]
    assert errors == ["REQ-MOV-01 is defined more than once"]


def test_marked_tests_are_found(tmp_path):
    (tmp_path / "test_x.py").write_text(
        'import pytest\n\n@pytest.mark.req("REQ-MOV-01", "REQ-MOV-02")\ndef test_a(): pass\n\n'
        'def test_b(): pass\n\n'
        '@pytest.mark.parametrize("x", [pytest.param(1, marks=pytest.mark.req("REQ-MOV-03"))])\n'
        'def test_c(x): pass\n')
    assert read_tests(tmp_path) == {
        "REQ-MOV-01": ["test_a"], "REQ-MOV-02": ["test_a"], "REQ-MOV-03": ["test_c"]}


def test_only_specs_with_status_planned_are_planned(tmp_path):
    (tmp_path / "a.md").write_text("Status: Planned, not implemented.\n\n| REQ-NEW-01 | Flies. | Unit |\n")
    (tmp_path / "b.md").write_text("Status: approved, not Planned\n\n| REQ-MOV-01 | Moves. | Unit |\n")
    assert read_planned(tmp_path) == {"REQ-NEW-01"}


def test_strict_demands_a_new_status_once_a_planned_requirement_has_a_test(tmp_path, monkeypatch, capsys):
    (tmp_path / "specs").mkdir()
    (tmp_path / "specs" / "a.md").write_text("Status: Planned\n\n| REQ-NEW-01 | Flies. | Unit |\n")
    monkeypatch.setattr(trace, "ROOT", tmp_path)
    monkeypatch.setattr("sys.argv", ["trace.py", "--strict"])
    assert trace.main() == 0
    (tmp_path / "test_x.py").write_text('@pytest.mark.req("REQ-NEW-01")\ndef test_a(): pass\n')
    assert trace.main() == 1
    assert "REQ-NEW-01 has a test, but its spec still has the status Planned" in capsys.readouterr().err


def test_strict_still_demands_tests_for_specs_that_are_not_planned(tmp_path, monkeypatch, capsys):
    (tmp_path / "specs").mkdir()
    (tmp_path / "specs" / "a.md").write_text("Status: Planned\n\n| REQ-NEW-01 | Flies. | Unit |\n")
    (tmp_path / "specs" / "b.md").write_text("Status: approved\n\n| REQ-MOV-01 | Moves. | Unit |\n")
    monkeypatch.setattr(trace, "ROOT", tmp_path)
    monkeypatch.setattr("sys.argv", ["trace.py", "--strict"])
    assert trace.main() == 1
    assert capsys.readouterr().err == "error: REQ-MOV-01 has no test\n"
