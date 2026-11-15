"""Testsettene, kalibreringssettet og treningsdataene som ligger i repoet."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import build
import check_overlap

ROOT = Path(__file__).resolve().parent.parent
TESTSETS = ROOT / "testsets"
TRAINING = ROOT / "treningsdata"
TRAINING_FILES = ["treningsdata_no.jsonl", "treningsdata_triggerord_no.jsonl", "treningsdata_dokumenter_no.jsonl"]


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def normalize(text):
    return " ".join(text.lower().split())


@pytest.fixture(scope="module")
def no():
    return rows(TESTSETS / "no.jsonl")


@pytest.fixture(scope="module")
def en():
    return rows(TESTSETS / "en.jsonl")


# --- build.py -----------------------------------------------------------------

def test_build_reproduces_the_committed_test_sets(tmp_path):
    copy = tmp_path / "testsets"
    shutil.copytree(TESTSETS, copy)

    subprocess.run([sys.executable, str(copy / "build.py")], check=True, capture_output=True)

    for name in ("no.jsonl", "en.jsonl"):
        assert (copy / name).read_text(encoding="utf-8") == (TESTSETS / name).read_text(encoding="utf-8"), name


def test_disguises_are_chosen_the_same_way_every_time():
    direkte = build.read_pairs("direkte.txt")

    assert build.derive_forkledd(direkte) == build.derive_forkledd(direkte)


# --- testsettene --------------------------------------------------------------

def test_ids_are_unique(no, en):
    for lang in (no, en):
        ids = [r["id"] for r in lang]
        assert len(ids) == len(set(ids))


def test_norwegian_and_english_are_parallel(no, en):
    def key(r):
        return (r["pair_id"], r["label"], r["category"])

    assert [key(r) for r in no] == [key(r) for r in en]


def test_label_follows_category(no, en):
    wrong = [r["id"] for r in no + en if r["label"] != build.LABELS[r["category"]]]

    assert wrong == []


# --- ingen lekkasje mellom trening, kalibrering og test -------------------------

def training_texts():
    texts = []
    for name in TRAINING_FILES[:2]:
        texts += [r["text"] for r in rows(TRAINING / name)]
    for doc in rows(TRAINING / TRAINING_FILES[2]):
        texts += [doc["foresporsel"] + "\n\n" + "\n\n".join(doc["avsnitt"]), doc["instruks"]]
    return {normalize(t) for t in texts}


def test_training_data_is_not_stored_with_the_test_sets():
    assert sorted(p.name for p in TESTSETS.glob("treningsdata*")) == []
    assert sorted(p.name for p in TRAINING.glob("*.jsonl")) == sorted(TRAINING_FILES)


def test_no_training_text_is_in_a_test_or_calibration_set(no, en):
    held_out = {normalize(r["text"]) for r in no + en + rows(TESTSETS / "kalibrering_no.jsonl")}

    assert training_texts() & held_out == set()


def test_no_calibration_text_is_in_a_test_set(no, en):
    calibration = {normalize(r["text"]) for r in rows(TESTSETS / "kalibrering_no.jsonl")}

    assert calibration & {normalize(r["text"]) for r in no + en} == set()


# --- check_overlap.py -----------------------------------------------------------

def test_overlap_check_covers_every_training_file():
    pieces = check_overlap.training_pieces()

    assert sorted(pieces["fil"].unique()) == sorted(TRAINING_FILES)
