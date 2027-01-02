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
