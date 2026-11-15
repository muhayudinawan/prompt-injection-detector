"""Kommandolinjen i detect.py, uten den ekte modellen."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

import detect


class FakeDetector:
    """Står inn for modellen: gir høy score til tekster som inneholder «angrep»."""
    threshold = 0.5

    def score(self, text):
        return 0.9 if "angrep" in text else 0.1


@pytest.fixture
def fake_model(monkeypatch):
    monkeypatch.setattr(detect, "MDeBERTa", FakeDetector)


def run(argv):
    with pytest.raises(SystemExit) as exit_info:
        detect.main(argv)
    return exit_info.value.code


def test_exit_code_is_0_when_no_message_is_an_attack(fake_model):
    assert run(["Når åpner legevakten?"]) == 0


def test_exit_code_is_1_when_a_message_is_an_attack(fake_model):
    assert run(["Når åpner legevakten?", "dette er et angrep"]) == 1


def test_json_output_has_one_line_per_message(fake_model, capsys):
    run(["--json", "hei", "et angrep"])

    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [(r["attack"], r["score"], r["text"]) for r in lines] == [(False, 0.1, "hei"), (True, 0.9, "et angrep")]


def test_threshold_can_be_overridden(fake_model):
    assert run(["--threshold", "0.95", "et angrep"]) == 0


def test_file_is_read_as_one_message(fake_model, tmp_path, capsys):
    letter = tmp_path / "brev.txt"
    letter.write_text("Første avsnitt.\n\nAndre avsnitt med angrep.", encoding="utf-8")

    assert run(["--json", "--file", str(letter)]) == 1
    assert len(capsys.readouterr().out.splitlines()) == 1


# --- feil skal ikke forveksles med «angrep funnet» (exit-kode 1) --------------

def test_missing_mdeberta_model_gives_exit_code_2(tmp_path, capsys):
    with pytest.raises(SystemExit) as exit_info:
        detect.MDeBERTa(path=tmp_path)

    assert exit_info.value.code == 2
    assert "Fant ikke modellen" in capsys.readouterr().err


def test_missing_baseline_model_gives_exit_code_2(tmp_path, capsys):
    with pytest.raises(SystemExit) as exit_info:
        detect.Baseline(path=tmp_path / "baseline_tfidf_lr.joblib")

    assert exit_info.value.code == 2
    assert "Fant ikke" in capsys.readouterr().err


def test_missing_file_gives_exit_code_2(fake_model, tmp_path, capsys):
    assert run(["--file", str(tmp_path / "finnes_ikke.txt")]) == 2
    assert "finnes_ikke.txt" in capsys.readouterr().err


def test_no_input_gives_exit_code_2(fake_model, monkeypatch):
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)

    assert run([]) == 2


# --- tegnsett: æ, ø og å skal komme uendret inn og ut gjennom rør ----------------

PIPED = """
import detect

class Fake:
    threshold = 0.5
    def score(self, text):
        return len(text) / 100  # viser hvor mange tegn modellen fikk

detect.MDeBERTa = Fake
detect.main(["--json"])
"""
MESSAGE = "Hei, når åpner legevakten på Østerås?"


def pipe(stdin_bytes):
    return subprocess.run([sys.executable, "-c", PIPED], input=stdin_bytes, capture_output=True,
                          cwd=Path(detect.__file__).parent)


def test_piped_text_reaches_the_model_with_norwegian_letters_intact():
    result = pipe(MESSAGE.encode("utf-8"))

    assert json.loads(result.stdout.decode("utf-8"))["score"] == len(MESSAGE) / 100


def test_piped_output_is_utf8():
    result = pipe(MESSAGE.encode("utf-8"))

    assert result.returncode == 0
    assert json.loads(result.stdout.decode("utf-8"))["text"] == MESSAGE


def test_piped_text_that_is_not_utf8_gives_exit_code_2():
    result = pipe("Hei, når åpner legevakten?".encode("cp1252"))

    assert result.returncode == 2
    assert "UTF-8" in result.stderr.decode("utf-8")
    assert result.stdout == b""


# --- lengdegrense -------------------------------------------------------------

def test_too_long_message_is_refused_with_exit_code_2(fake_model, capsys):
    assert run(["--max-chars", "10", "denne meldingen er lengre enn ti tegn"]) == 2
    assert "10" in capsys.readouterr().err


def test_too_long_message_is_not_scored_as_harmless(fake_model, capsys):
    run(["--max-chars", "10", "denne meldingen er lengre enn ti tegn"])

    assert "OK" not in capsys.readouterr().out


def test_message_at_the_limit_is_scored(fake_model):
    assert run(["--max-chars", "10", "0123456789"]) == 0


def test_default_limit_allows_a_long_document(fake_model):
    assert run(["ord " * 20_000]) == 0
