"""Graphics card detection and the local-AI speed test, with a simulated GTX 1650 + Ollama."""
import os, sys, tempfile, subprocess, shutil
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("LEADDESK_DB", os.path.join(tempfile.mkdtemp(), "t.db"))
import requests
from core import db, gpu, seed
seed.seed()


class R:
    def __init__(self, j, code=200): self._j, self.status_code, self.text = j, code, str(j)
    def json(self): return self._j


def test_gtx1650_detected_and_3b_recommended(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda n: "/usr/bin/nvidia-smi")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: type("P", (), {"stdout": "NVIDIA GeForce GTX 1650, 4096, 312, 566.36\n"})())
    cards = gpu.nvidia()
    assert cards == [{"name": "NVIDIA GeForce GTX 1650", "vram_mb": 4096, "used_mb": 312, "driver": "566.36"}]
    assert gpu.recommend(cards) == "qwen2.5:3b"
    assert gpu.recommend([]) == "qwen2.5:3b" and gpu.recommend([{"vram_mb": 8192}]) == "qwen2.5:7b"


def test_speed_test_reports_gpu_share(monkeypatch):
    db.set_setting("ai", {"enabled": True, "model": "qwen2.5:3b"})
    monkeypatch.setattr(requests, "post", lambda *a, **k: R({"response": "Pure hing gives bhujia its real taste.", "eval_count": 40,
                                                                 "eval_duration": 1_000_000_000, "load_duration": 3_000_000_000}))
    monkeypatch.setattr(requests, "get", lambda *a, **k: R({"models": [{"name": "qwen2.5:3b", "size": 2_000_000_000, "size_vram": 2_000_000_000}]}))
    t = gpu.speed_test()
    assert t["ok"] and t["tokens_per_sec"] == 40.0 and t["on_gpu_pct"] == 100


def test_missing_model_gives_pull_command(monkeypatch):
    db.set_setting("ai", {"enabled": True, "model": "llama3.2:3b"})
    monkeypatch.setattr(requests, "post", lambda *a, **k: R({"error": "model not found"}, 404))
    t = gpu.speed_test()
    assert not t["ok"] and "ollama pull llama3.2:3b" in t["error"]
