"""Model installation and loading use the same directory (SB_MODEL_DIR or <data>/models)."""

import sys
import types
from pathlib import Path

from second_brain.adapters import engine_status
from second_brain.local_media import speech_directory
from second_brain.providers import install_model, model_root


def test_model_root_follows_sb_model_dir(tmp_path, monkeypatch):
    monkeypatch.delenv("SB_MODEL_DIR", raising=False)
    assert model_root(tmp_path / "data") == (tmp_path / "data" / "models").resolve()
    monkeypatch.setenv("SB_MODEL_DIR", str(tmp_path / "shared"))
    assert model_root(tmp_path / "data") == (tmp_path / "shared").resolve()


def test_embedding_model_is_installed_where_it_is_loaded(tmp_path, monkeypatch):
    shared = tmp_path / "shared"
    monkeypatch.setenv("SB_MODEL_DIR", str(shared))
    used = {}

    class TextEmbedding:
        def __init__(self, name, cache_dir):
            used["cache_dir"] = cache_dir
            snapshot = Path(cache_dir) / "snapshot"
            snapshot.mkdir(parents=True)
            (snapshot / "model.onnx").write_bytes(b"synthetic")
            self.model = types.SimpleNamespace(_model_dir=str(snapshot))

        def embed(self, texts):
            return iter([[0.0]])

    monkeypatch.setitem(sys.modules, "fastembed", types.SimpleNamespace(TextEmbedding=TextEmbedding))
    install_model(tmp_path / "data")
    assert Path(used["cache_dir"]) == shared.resolve()
    assert (shared / "ready.json").exists()


def test_speech_directory_reads_the_shared_model_directory(tmp_path, monkeypatch):
    speech = tmp_path / "shared" / "speech"
    speech.mkdir(parents=True)
    (speech / "ready.json").write_text("{}", encoding="utf-8")
    monkeypatch.setenv("SB_MODEL_DIR", str(tmp_path / "shared"))
    assert speech_directory(tmp_path / "data") == speech.resolve()


def test_engine_status_uses_the_same_directory(brain, tmp_path, monkeypatch):
    monkeypatch.setenv("SB_MODEL_DIR", str(tmp_path / "shared"))
    assert any(engine["id"] == "economy" for engine in engine_status(brain))
