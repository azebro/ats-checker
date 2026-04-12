from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from ats_checker.cli import main

pytestmark = pytest.mark.unit

FIXTURE_PATH = Path(__file__).resolve().parents[1] / "fixtures" / "cvs" / "uk_standard_01.txt"


@pytest.fixture()
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture()
def cv_file(tmp_path: Path) -> Path:
    """Create a minimal text CV in a temp directory."""
    content = FIXTURE_PATH.read_text(encoding="utf-8") if FIXTURE_PATH.exists() else (
        "Jane Doe\njane@example.com\n+44 7700 900123\nLondon\n\n"
        "Personal Statement\nExperienced engineer.\n\n"
        "Key Skills\nPython\nSQL\n\n"
        "Career History\nEngineer | Acme Ltd | 2020-2024\n"
        "Built things.\n\n"
        "Education\nBSc Computer Science | University of London | 2019\n"
    )
    f = tmp_path / "test_cv.txt"
    f.write_text(content, encoding="utf-8")
    return f


@pytest.fixture()
def jd_file(tmp_path: Path) -> Path:
    content = (
        "Senior Software Engineer\n\n"
        "Requirements:\n"
        "- Python\n- SQL\n- Django\n- AWS\n\n"
        "Responsibilities:\n"
        "- Develop APIs\n- Maintain infrastructure\n"
    )
    f = tmp_path / "jd.txt"
    f.write_text(content, encoding="utf-8")
    return f


@pytest.fixture()
def cover_letter_file(tmp_path: Path) -> Path:
    content = (
        "Dear Hiring Manager,\n\n"
        "I am writing to express my interest in the position. "
        "I have experience with Python, SQL, and cloud infrastructure. " * 15
        + "\n\nKind regards,\nJane Doe"
    )
    f = tmp_path / "cover.txt"
    f.write_text(content, encoding="utf-8")
    return f


class TestValidateCommand:
    def test_validate_table_output(self, runner: CliRunner, cv_file: Path) -> None:
        result = runner.invoke(main, ["validate", str(cv_file), "--format", "table"])
        assert result.exit_code == 0
        assert "ATS Compatibility Score" in result.output

    def test_validate_json_output(self, runner: CliRunner, cv_file: Path) -> None:
        result = runner.invoke(main, ["validate", str(cv_file), "--format", "json"])
        assert result.exit_code == 0
        output = result.output.strip()
        json_start = output.index("{")
        data = json.loads(output[json_start:])
        assert "total_score" in data

    def test_validate_markdown_output(self, runner: CliRunner, cv_file: Path) -> None:
        result = runner.invoke(main, ["validate", str(cv_file), "--format", "markdown"])
        assert result.exit_code == 0
        assert "# ATS Compatibility Report" in result.output
        assert "## Dimension Breakdown" in result.output

    def test_validate_with_jd(
        self, runner: CliRunner, cv_file: Path, jd_file: Path
    ) -> None:
        result = runner.invoke(
            main, ["validate", str(cv_file), "--jd", str(jd_file), "-f", "json"]
        )
        assert result.exit_code == 0
        # Strip any log/warning lines before the JSON object
        output = result.output.strip()
        json_start = output.index("{")
        data = json.loads(output[json_start:])
        assert "total_score" in data

    def test_validate_with_cover_letter(
        self, runner: CliRunner, cv_file: Path, cover_letter_file: Path
    ) -> None:
        result = runner.invoke(
            main,
            ["validate", str(cv_file), "-c", str(cover_letter_file), "-f", "json"],
        )
        assert result.exit_code == 0
        output = result.output.strip()
        json_start = output.index("{")
        data = json.loads(output[json_start:])
        assert "cover_letter" in data

    def test_validate_cover_letter_in_table(
        self, runner: CliRunner, cv_file: Path, cover_letter_file: Path
    ) -> None:
        result = runner.invoke(
            main, ["validate", str(cv_file), "-c", str(cover_letter_file)]
        )
        assert result.exit_code == 0
        assert "Cover Letter Score" in result.output


class TestMissingFileError:
    def test_missing_cv_file(self, runner: CliRunner) -> None:
        result = runner.invoke(main, ["validate", "/nonexistent/cv.pdf"])
        assert result.exit_code != 0

    def test_missing_jd_file(self, runner: CliRunner, cv_file: Path) -> None:
        result = runner.invoke(
            main, ["validate", str(cv_file), "--jd", "/nonexistent/jd.txt"]
        )
        assert result.exit_code != 0


class TestInvalidProfile:
    def test_invalid_profile_error(self, runner: CliRunner, cv_file: Path) -> None:
        result = runner.invoke(
            main, ["validate", str(cv_file), "--profile", "nonexistent_profile"]
        )
        assert result.exit_code != 0
        assert "Unknown profile" in result.stderr


class TestListProfiles:
    def test_list_profiles_output(self, runner: CliRunner) -> None:
        result = runner.invoke(main, ["list-profiles"])
        assert result.exit_code == 0
        assert "uk" in result.output.lower()
        assert "Name" in result.output


class TestListATS:
    def test_list_ats_output(self, runner: CliRunner) -> None:
        result = runner.invoke(main, ["list-ats"])
        assert result.exit_code == 0
        assert "ID" in result.output
        assert "Name" in result.output


class TestShowConfig:
    def test_show_config_output(self, runner: CliRunner) -> None:
        result = runner.invoke(main, ["show-config"])
        assert result.exit_code == 0
        assert "environment=" in result.output
        assert "api=" in result.output


class TestVersionFlag:
    def test_version(self, runner: CliRunner) -> None:
        result = runner.invoke(main, ["--version"])
        assert result.exit_code == 0
        assert "0.1.0" in result.output
