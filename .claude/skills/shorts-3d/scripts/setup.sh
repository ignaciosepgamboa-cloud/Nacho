#!/usr/bin/env bash
# Instala todo lo necesario para la skill shorts-3d y verifica que funcione.
# Idempotente: se puede ejecutar cada vez que empieza una sesión nueva.
#   bash .claude/skills/shorts-3d/scripts/setup.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"

say() { printf '\n\033[1m[setup] %s\033[0m\n' "$*"; }

# 1) Paquetes del sistema (Linux/Debian/Ubuntu). En macOS: brew install ffmpeg
if command -v apt-get >/dev/null 2>&1; then
  need=()
  for p in ffmpeg libegl1 libgl1 libxkbcommon0 libsm6 libxi6 libxrender1 libxxf86vm1 libxfixes3 fonts-noto-color-emoji espeak-ng; do
    dpkg -s "$p" >/dev/null 2>&1 || need+=("$p")
  done
  if [ ${#need[@]} -gt 0 ]; then
    say "apt: instalando ${need[*]}"
    SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo"
    $SUDO apt-get update -qq || true
    $SUDO apt-get install -y -qq "${need[@]}" >/dev/null || say "AVISO: algunos paquetes apt fallaron (${need[*]})"
  fi
fi
command -v ffmpeg >/dev/null || { echo "Falta ffmpeg"; exit 1; }

# 2) Python + Blender como módulo (bpy). bpy 5.x requiere Python 3.13.
PY="${PYTHON:-python3}"
ver=$($PY -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')
if [ "$ver" != "3.13" ]; then
  say "Python $ver detectado; bpy necesita 3.13."
  if command -v uv >/dev/null 2>&1; then
    uv python install 3.13 >/dev/null
    uv venv --python 3.13 "$HERE/../.venv" >/dev/null
    PY="$HERE/../.venv/bin/python"
    say "Usando venv: $PY  (exporta PYTHON=$PY o ejecuta make_short.py con ese python)"
  else
    echo "Instala Python 3.13 (o 'uv': https://docs.astral.sh/uv/) y vuelve a correr este script."; exit 1
  fi
fi
if ! $PY -c 'import bpy' >/dev/null 2>&1; then
  say "pip: instalando bpy (Blender como módulo, ~400 MB)"
  $PY -m pip install -q bpy || $PY -m pip install -q --break-system-packages bpy
fi
$PY -c 'import numpy, PIL' >/dev/null 2>&1 || $PY -m pip install -q numpy pillow || $PY -m pip install -q --break-system-packages numpy pillow

# 3) Voz del narrador
#    - ElevenLabs (recomendado): solo necesita la API key -> export ELEVENLABS_API_KEY=...
#      o guardarla en .claude/skills/shorts-3d/assets/elevenlabs_key.txt (ignorado por git)
#    - Piper (gratis, local): paquete + un modelo de voz en español (~60 MB)
$PY -c 'import importlib.util,sys; sys.exit(0 if (importlib.util.find_spec("piper_tts") or importlib.util.find_spec("piper")) else 1)' 2>/dev/null \
  || $PY -m pip install -q piper-tts 2>/dev/null || $PY -m pip install -q --break-system-packages piper-tts 2>/dev/null || say "AVISO: no se pudo instalar piper-tts"
VOICES="$HERE/../assets/voices"; mkdir -p "$VOICES"
if ! ls "$VOICES"/*.onnx >/dev/null 2>&1; then
  say "Descargando voz Piper en español (es_MX-claude-high)…"
  ( cd "$VOICES" && $PY -m piper.download_voices es_MX-claude-high >/dev/null 2>&1 ) \
    || ( cd "$VOICES" && B=https://huggingface.co/rhasspy/piper-voices/resolve/main/es/es_MX/claude/high \
         && curl -sSfLO "$B/es_MX-claude-high.onnx" && curl -sSfLO "$B/es_MX-claude-high.onnx.json" ) \
    || say "AVISO: sin internet para bajar la voz Piper; se usará ElevenLabs (si hay key) o espeak-ng"
fi
if [ -n "${ELEVENLABS_API_KEY:-}" ] || [ -s "$HERE/../assets/elevenlabs_key.txt" ]; then
  echo "  ElevenLabs: API key encontrada"
else
  echo "  ElevenLabs: sin API key (opcional). Voces disponibles: $(ls "$VOICES"/*.onnx 2>/dev/null | xargs -n1 basename 2>/dev/null | tr '\n' ' ')"
fi

# 4) Verificación: render de prueba de 1 frame + audio
say "Verificando render 3D…"
TMP="$(mktemp -d)"
cat > "$TMP/t.json" <<'EOF'
{"duration": 5, "actors": [{"id": "a", "type": "character"}], "timeline": [], "texts": [{"text": "ok ✅", "start": 0, "end": 5}]}
EOF
$PY "$HERE/scene.py" "$TMP/t.json" --out "$TMP/f" --quality preview --stills 1 >/dev/null 2>&1 \
  && [ -s "$TMP/f/still_01.00s.png" ] && echo "  render OK ($($PY -c 'import bpy; print(bpy.app.version_string)'))" \
  || { echo "  ERROR en render. Prueba: $PY $HERE/scene.py $TMP/t.json --out $TMP/f --quality preview --stills 1"; exit 1; }
$PY "$HERE/audio.py" mix --cues "$TMP/f/sfx_cues.json" --spec "$TMP/t.json" --out "$TMP/a.wav" >/dev/null && echo "  audio OK"
$PY "$HERE/narrator.py" "Prueba de voz" --out "$TMP/v.wav" 2>/dev/null | grep -o "con .*" | sed "s/^/  voz OK /" || echo "  AVISO: voz no disponible"
rm -rf "$TMP"
say "Todo listo. Núcleos CPU: $(nproc 2>/dev/null || sysctl -n hw.ncpu)"
