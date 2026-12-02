"""Your graphics card and the local AI (Ollama). Everything here runs on this laptop — no API keys, no tokens to buy.

A GTX 1650 has 4 GB of video memory: models up to about 3 billion parameters (≈2 GB) fit entirely on it and answer
quickly; 4B models partly spill into normal RAM and get slower; 7B+ models run mostly on the processor."""
import os
import shutil
import subprocess
import sys
import time

from . import emailer

IS_WIN = sys.platform.startswith("win")

# (model, download size GB, what it is good for) — chosen for 4 GB cards first
SUGGESTIONS = [
    ("qwen2.5:3b", 1.9, "Default. Fits fully on a 4 GB card. Good English + basic Hindi."),
    ("llama3.2:3b", 2.0, "Fits fully on a 4 GB card. Natural, friendly English."),
    ("gemma3:1b", 0.8, "Tiny and very fast; simpler writing."),
    ("qwen2.5:7b", 4.7, "Better writing, but too big for 4 GB — runs mostly on the processor (slow)."),
]


def nvidia():
    """[{name, vram_mb, used_mb, driver}] for NVIDIA cards, [] when none / no driver."""
    exe = shutil.which("nvidia-smi")
    if not exe and IS_WIN:
        for p in (r"C:\Windows\System32\nvidia-smi.exe", r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"):
            if os.path.exists(p):
                exe = p
                break
    if not exe:
        return []
    try:
        out = subprocess.run([exe, "--query-gpu=name,memory.total,memory.used,driver_version", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=8, **({"creationflags": 0x08000000} if IS_WIN else {})).stdout
    except Exception:
        return []
    cards = []
    for line in out.strip().splitlines():
        parts = [x.strip() for x in line.split(",")]
        if len(parts) >= 4:
            try:
                cards.append({"name": parts[0], "vram_mb": int(float(parts[1])), "used_mb": int(float(parts[2])), "driver": parts[3]})
            except ValueError:
                continue
    return cards


def loaded_models():
    """What Ollama has in memory right now and how much of it sits on the graphics card."""
    import requests
    s = emailer.ai_settings()
    try:
        r = requests.get(s["url"].rstrip("/") + "/api/ps", timeout=4)
        out = []
        for m in r.json().get("models", []):
            size, vram = m.get("size") or 0, m.get("size_vram") or 0
            out.append({"name": m.get("name"), "size_gb": round(size / 1e9, 1),
                        "on_gpu_pct": round(100 * vram / size) if size else 0})
        return out
    except Exception:
        return None


def recommend(cards):
    vram = max((c["vram_mb"] for c in cards), default=0)
    if vram >= 7500:
        return "qwen2.5:7b"
    if vram >= 3500:
        return "qwen2.5:3b"
    return "gemma3:1b" if vram else "qwen2.5:3b"


def status():
    cards = nvidia()
    return {"gpus": cards, "recommended": recommend(cards), "suggestions": [
        {"model": m, "size_gb": sz, "note": n} for m, sz, n in SUGGESTIONS], "loaded": loaded_models()}


def speed_test():
    """Ask the model for a short sentence and measure how fast it writes. Shows whether the GPU is doing the work."""
    import requests
    s = emailer.ai_settings()
    t0 = time.time()
    try:
        r = requests.post(s["url"].rstrip("/") + "/api/generate", timeout=180, json={
            "model": s["model"], "stream": False, "keep_alive": "10m",
            "prompt": "In one sentence, tell a namkeen manufacturer why pure hing improves the taste of their bhujia.",
            "options": {"num_predict": 60, "temperature": 0.5}})
    except Exception as e:
        return {"ok": False, "error": f"Could not reach Ollama at {s['url']} ({str(e)[:80]}). Is it installed and running?"}
    if r.status_code != 200:
        msg = r.text[:200]
        if "not found" in msg:
            msg = f"The model “{s['model']}” is not downloaded yet. In a terminal run:  ollama pull {s['model']}"
        return {"ok": False, "error": msg}
    j = r.json()
    n, dur = j.get("eval_count") or 0, (j.get("eval_duration") or 0) / 1e9
    loaded = loaded_models() or []
    gpu = next((m["on_gpu_pct"] for m in loaded if (m["name"] or "").split(":")[0] == s["model"].split(":")[0]), None)
    return {"ok": True, "text": (j.get("response") or "").strip(), "tokens_per_sec": round(n / dur, 1) if dur else None,
            "seconds": round(time.time() - t0, 1), "load_seconds": round((j.get("load_duration") or 0) / 1e9, 1),
            "on_gpu_pct": gpu, "model": s["model"]}
