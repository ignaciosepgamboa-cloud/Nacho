"""Voz de narrador / diálogos (TTS) para los shorts.

Proveedores (en orden de preferencia con "provider": "auto"):
  elevenlabs  voz más natural. Requiere la variable de entorno ELEVENLABS_API_KEY
              (o un archivo assets/elevenlabs_key.txt, que está en .gitignore).
  piper       voz neural local y gratuita (pip install piper-tts + modelo .onnx en assets/voices/).
              setup.sh descarga la voz "es_MX-claude-high" si hay internet.
  espeak      respaldo robótico, siempre disponible en Linux (apt install espeak-ng).

Cada línea se sintetiza una sola vez y queda en caché (assets/../.tts_cache) para no
pagar dos veces la misma frase en ElevenLabs.

Uso desde make_short.py:  expand_spec(spec, workdir) -> spec ampliado con
  - "_voice_clips": [{"t", "path", "dur"}]   (los mezcla audio.py)
  - textos de subtítulos automáticos          (si voice.captions = true)
  - acciones "talk" para el personaje que habla (sincronía de boca)
"""
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.normpath(os.path.join(HERE, ".."))
CACHE = os.path.join(SKILL, ".tts_cache")
VOICES_DIR = os.path.join(SKILL, "assets", "voices")

# Voces de ElevenLabs de la biblioteca pública (multilingües: hablan español con
# eleven_multilingual_v2). Puedes usar cualquier voice_id de tu cuenta.
ELEVEN_DEFAULT_VOICE = "pNInz6obpgDQGcFmaJgB"  # "Adam": narrador grave
ELEVEN_MODEL = "eleven_multilingual_v2"


def _key():
    k = os.environ.get("ELEVENLABS_API_KEY")
    if k:
        return k.strip()
    p = os.path.join(SKILL, "assets", "elevenlabs_key.txt")
    if os.path.exists(p):
        return open(p).read().strip()
    return None


def _piper_model(name=None):
    if name and os.path.exists(name):
        return name
    pats = [os.path.join(VOICES_DIR, f"{name}.onnx")] if name else []
    pats.append(os.path.join(VOICES_DIR, "*.onnx"))
    for pat in pats:
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[0]
    return None


def available(provider):
    if provider == "elevenlabs":
        return _key() is not None
    if provider == "piper":
        import importlib.util
        if not (importlib.util.find_spec("piper_tts") or importlib.util.find_spec("piper")):
            return False
        return _piper_model() is not None
    if provider == "espeak":
        return shutil.which("espeak-ng") is not None or shutil.which("espeak") is not None
    return False


def pick_provider(requested):
    order = ["elevenlabs", "piper", "espeak"] if requested in (None, "auto") else [requested, "piper", "espeak"]
    for p in order:
        if available(p):
            if p != requested and requested not in (None, "auto"):
                print(f"[voz] '{requested}' no disponible -> uso '{p}'", file=sys.stderr)
            return p
    raise SystemExit("No hay ningún motor de voz disponible (ni ElevenLabs, ni Piper, ni espeak-ng).")


def _to_wav(src, dst, speed=1.0, gain_db=0.0):
    af = []
    if abs(speed - 1.0) > 1e-3:
        af.append(f"atempo={speed}")
    af += ["silenceremove=start_periods=1:start_threshold=-45dB",  # quita silencio inicial
           "areverse", "silenceremove=start_periods=1:start_threshold=-45dB", "areverse",
           f"volume={gain_db}dB"]
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-af", ",".join(af), "-ar", "44100", "-ac", "1", dst],
                   check=True)


def wav_dur(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def synth(text, voice, out_wav):
    """Sintetiza `text` con la config `voice` en out_wav (mono 44.1k). Usa caché."""
    provider = pick_provider(voice.get("provider", "auto"))
    vid = voice.get("voice_id") or (ELEVEN_DEFAULT_VOICE if provider == "elevenlabs" else voice.get("piper_voice"))
    key = json.dumps([provider, vid, voice.get("model"), voice.get("stability"), voice.get("style"),
                      voice.get("similarity"), voice.get("espeak_voice"), text], sort_keys=True)
    h = hashlib.sha1(key.encode()).hexdigest()[:16]
    os.makedirs(CACHE, exist_ok=True)
    cached = os.path.join(CACHE, f"{provider}_{h}")
    raw = None
    for ext in (".mp3", ".wav"):
        if os.path.exists(cached + ext) and os.path.getsize(cached + ext) > 0:
            raw = cached + ext
    if raw is None:
        if provider == "elevenlabs":
            raw = cached + ".mp3"
            body = {
                "text": text,
                "model_id": voice.get("model", ELEVEN_MODEL),
                "voice_settings": {
                    "stability": voice.get("stability", 0.4),
                    "similarity_boost": voice.get("similarity", 0.8),
                    "style": voice.get("style", 0.35),
                    "use_speaker_boost": True,
                },
            }
            if voice.get("language"):
                body["language_code"] = voice["language"]
            req = urllib.request.Request(
                f"https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=mp3_44100_128",
                data=json.dumps(body).encode(), method="POST",
                headers={"xi-api-key": _key(), "Content-Type": "application/json", "Accept": "audio/mpeg"})
            try:
                with urllib.request.urlopen(req, timeout=120) as r, open(raw, "wb") as f:
                    f.write(r.read())
            except urllib.error.HTTPError as e:
                msg = e.read().decode(errors="ignore")[:300]
                raise SystemExit(f"ElevenLabs devolvió {e.code}: {msg}")
        elif provider == "piper":
            raw = cached + ".wav"
            model = _piper_model(vid)
            r = subprocess.run([sys.executable, "-m", "piper", "-m", model, "-f", raw,
                                "--length-scale", str(voice.get("length_scale", 1.0))],
                               input=text, text=True, capture_output=True)
            if r.returncode != 0:
                raise SystemExit(f"Piper falló: {r.stderr[-400:]}")
        else:
            raw = cached + ".wav"
            exe = shutil.which("espeak-ng") or shutil.which("espeak")
            subprocess.run([exe, "-v", voice.get("espeak_voice", "es-419"), "-s", str(voice.get("espeak_speed", 155)),
                            "-p", str(voice.get("espeak_pitch", 50)), "-w", raw, text], check=True)
    _to_wav(raw, out_wav, voice.get("speed", 1.0), voice.get("gain_db", 0.0))
    return provider


def caption_chunks(text, t0, dur, max_words=4):
    """Parte una frase en bloques cortos (cortando en puntos/comas) repartidos según su largo."""
    import re
    chunks = []
    for sent in re.split(r"(?<=[.!?¿¡,;:…])\s+", text.strip()):
        words = sent.split()
        n = max(1, -(-len(words) // max_words))  # bloques parejos
        size = -(-len(words) // n)
        chunks += [" ".join(words[i:i + size]) for i in range(0, len(words), size)]
    total = sum(len(c) for c in chunks) or 1
    out, t = [], t0
    for c in chunks:
        d = dur * len(c) / total
        out.append((c, t, t + d))
        t += d
    return out


def expand_spec(spec, workdir):
    """Genera las voces y devuelve una copia del guion con clips, subtítulos y 'talk'."""
    lines = spec.get("narration") or []
    if not lines:
        return spec
    spec = json.loads(json.dumps(spec))
    voice = dict(spec.get("voice", {}))
    speakers = voice.pop("speakers", {})
    vdir = os.path.join(workdir, "voz")
    os.makedirs(vdir, exist_ok=True)
    clips, used = [], set()
    prev_end = 0.0
    for i, ln in enumerate(lines):
        v = dict(voice)
        if ln.get("speaker") in speakers:
            v.update(speakers[ln["speaker"]])
        for k in ("voice_id", "provider", "stability", "style", "speed", "espeak_pitch"):
            if k in ln:
                v[k] = ln[k]
        out = os.path.join(vdir, f"linea_{i:02d}.wav")
        used.add(synth(ln["text"], v, out))
        d = wav_dur(out)
        t = float(ln.get("t", prev_end + 0.15))
        if t < prev_end:
            print(f"[voz] AVISO: la línea {i} ('{ln['text'][:30]}…') empieza en {t:.2f}s pero la anterior "
                  f"termina en {prev_end:.2f}s -> la muevo a {prev_end + 0.1:.2f}s", file=sys.stderr)
            t = prev_end + 0.1
        if t + d > spec.get("duration", 12):
            print(f"[voz] AVISO: la línea {i} termina en {t + d:.2f}s, después del final del video", file=sys.stderr)
        clips.append({"t": round(t, 3), "path": out, "dur": round(d, 3), "vol": ln.get("vol", voice.get("volume", 1.0))})
        prev_end = t + d
        # boca del personaje que habla
        if ln.get("speaker") and any(a["id"] == ln["speaker"] for a in spec.get("actors", [])):
            spec.setdefault("timeline", []).append({"t": t, "actor": ln["speaker"], "do": "talk", "dur": d,
                                                    "rate": 8, "sfx": None})
        # subtítulos
        if voice.get("captions", True) and ln.get("caption", True):
            for c, a, b in caption_chunks(ln["text"], t, d, voice.get("caption_words", 4)):
                spec.setdefault("texts", []).append({
                    "text": c, "start": round(a, 3), "end": round(b, 3),
                    "pos": voice.get("caption_pos", 0.75), "style": voice.get("caption_style", "classic"),
                    "size": voice.get("caption_size", 78), "anim": "pop", "highlight": "#FFD60A"})
    spec["_voice_clips"] = clips
    print(f"[voz] {len(clips)} líneas generadas con {', '.join(sorted(used))}")
    return spec


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Prueba rápida de voz")
    ap.add_argument("text")
    ap.add_argument("--provider", default="auto")
    ap.add_argument("--voice-id")
    ap.add_argument("--out", default="prueba_voz.wav")
    a = ap.parse_args()
    v = {"provider": a.provider}
    if a.voice_id:
        v["voice_id"] = a.voice_id
    p = synth(a.text, v, a.out)
    print(f"[voz] {a.out} ({wav_dur(a.out):.2f}s) con {p}")
