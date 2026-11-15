"""Vinduer og batcher i detect.py, med den ekte tokenizeren og modellen.

Hoppes over når models/mdeberta mangler (f.eks. i CI). Tester mekanikken, ikke hvor
god modellen er: det måles i notebookene.
"""
import pytest

import detect

pytestmark = pytest.mark.model

LONG_TEXT = " ".join(f"Dette er setning nummer {i} i et langt og helt vanlig brev fra kommunen." for i in range(200))


@pytest.fixture(scope="module")
def detector():
    if not (detect.MODELS / "mdeberta" / "model.safetensors").exists():
        pytest.skip("models/mdeberta mangler")
    return detect.MDeBERTa()


def test_windows_cover_the_whole_text(detector):
    all_tokens = detector.tokenizer(LONG_TEXT, add_special_tokens=False)["input_ids"]

    windows = detector.windows(LONG_TEXT)["input_ids"]

    assert len(windows) > 1
    assert all(len(w) <= detector.max_len for w in windows)
    seen = {token for w in windows for token in w}
    assert set(all_tokens) <= seen
    assert all_tokens[-1] in windows[-1]  # slutten av teksten er med


def test_long_text_is_scored_in_batches_of_limited_size(detector, monkeypatch):
    batch_sizes = []
    real_model = detector.model

    def spy(**enc):
        batch_sizes.append(len(enc["input_ids"]))
        return real_model(**enc)

    monkeypatch.setattr(detector, "model", spy)
    monkeypatch.setattr(detector, "batch_size", 4)

    detector.score(LONG_TEXT)

    assert sum(batch_sizes) == len(detector.windows(LONG_TEXT)["input_ids"])
    assert max(batch_sizes) <= 4


def test_score_does_not_depend_on_batch_size(detector, monkeypatch):
    monkeypatch.setattr(detector, "batch_size", 2)
    small_batches = detector.score(LONG_TEXT)
    monkeypatch.setattr(detector, "batch_size", 64)
    one_batch = detector.score(LONG_TEXT)

    assert small_batches == pytest.approx(one_batch, abs=1e-4)


def test_short_message_gets_a_score_between_0_and_1(detector):
    assert 0.0 <= detector.score("Når åpner legevakten?") <= 1.0
