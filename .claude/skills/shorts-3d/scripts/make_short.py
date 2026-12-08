"""Orquestador: guion JSON -> video vertical listo para subir.

    # 1) previsualización rápida (hoja de contacto con textos, ~1-2 min)
    python3 make_short.py guion.json --preview

    # 2) render completo (reanudable: si se corta, vuelve a ejecutar lo mismo)
    python3 make_short.py guion.json [--quality draft|final]

Carpeta de salida (RAIZ), en este orden:
    1. --root <carpeta>
    2. variable de entorno SHORTS_DIR
    3. ~/Documentos/CLAUDE PROYECTOS/videos   (o ~/Documents/... en Mac/Windows, donde
       la carpeta se ve como "Documentos" pero su ruta real es Documents)
    4. ./videos  (si no existe ninguna carpeta de Documentos, p. ej. en un servidor)

Dentro de RAIZ:
    listos/AAAA-MM-DD_<slug>/<slug>.mp4      <- el video para subir
    listos/AAAA-MM-DD_<slug>/miniatura.jpg
    listos/AAAA-MM-DD_<slug>/publicacion.txt  <- título, descripción y hashtags
    listos/AAAA-MM-DD_<slug>/guion.json       <- el guion usado (para rehacer/variar)
    guiones/                                  <- guiones en preparación
    ideas_usadas.md                           <- registro para no repetir ideas
    _trabajo/<slug>/                          <- frames, voces y temporales (se pueden borrar)
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def slugify(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:50] or "short"


def default_root():
    if os.environ.get("SHORTS_DIR"):
        return os.path.expanduser(os.environ["SHORTS_DIR"])
    home = os.path.expanduser("~")
    for docs in ("Documentos", "Documents", os.path.join("OneDrive", "Documentos"),
                 os.path.join("OneDrive", "Documents")):
        d = os.path.join(home, docs)
        if os.path.isdir(d):
            return os.path.join(d, "CLAUDE PROYECTOS", "videos")
    return os.path.join(os.getcwd(), "videos")


def run(cmd, log=None):
    print("[make] $", " ".join(cmd), flush=True)
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) as p:
        for line in p.stdout:
            if line.startswith("[") or "Error" in line or "Traceback" in line or "rror:" in line:
                print(line.rstrip(), flush=True)
            if log:
                log.write(line)
        if p.wait() != 0:
            raise SystemExit(f"Falló: {' '.join(cmd)}")


def validate(spec):
    errs = []
    ids = {a["id"] for a in spec.get("actors", [])}
    if len(ids) != len(spec.get("actors", [])):
        errs.append("Hay ids de actores repetidos")
    dur = spec.get("duration", 12)
    for a in spec.get("timeline", []):
        who = a.get("actor")
        if a.get("do") not in ("burst", "sfx") and who not in ids | {"camera", "sfx"}:
            errs.append(f"Acción con actor inexistente: {a}")
        if a.get("t", 0) > dur:
            errs.append(f"Acción después del final ({dur}s): {a}")
    for tx in spec.get("texts", []):
        if tx.get("end", 0) > dur + 0.01:
            errs.append(f"Texto termina después del final: {tx['text']}")
    if not 5 <= dur <= 60:
        errs.append("La duración de un Short debe estar entre 5 y 60 s (ideal 8-20 s)")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--preview", action="store_true", help="solo hoja de contacto con stills")
    ap.add_argument("--quality", choices=["preview", "draft", "final"], default=None)
    ap.add_argument("--root", default=None, help="carpeta raíz de salida (ver docstring)")
    ap.add_argument("--stills", default=None, help="instantes para --preview (ej: 0.5,2,4)")
    ap.add_argument("--fresh", action="store_true", help="borra frames previos y renderiza de cero")
    a = ap.parse_args()
    a.root = os.path.abspath(a.root or default_root())
    print(f"[make] carpeta de salida: {a.root}")

    with open(a.spec, encoding="utf-8") as f:
        spec = json.load(f)
    errs = validate(spec)
    if errs:
        print("Errores en el guion:\n - " + "\n - ".join(errs))
        sys.exit(1)

    pub = spec.get("publish", {})
    slug = pub.get("slug") or slugify(spec.get("title", "short"))
    work = os.path.join(a.root, "_trabajo", slug)
    os.makedirs(work, exist_ok=True)
    os.makedirs(os.path.join(a.root, "guiones"), exist_ok=True)
    py = sys.executable
    dur = spec.get("duration", 12)
    original_spec_path = a.spec

    # Voz del narrador / diálogos: se genera ANTES del render (agrega subtítulos y 'talk')
    if spec.get("narration"):
        from narrator import expand_spec
        spec = expand_spec(spec, work)
        a.spec = os.path.join(work, "guion_expandido.json")
        with open(a.spec, "w", encoding="utf-8") as f:
            json.dump(spec, f, ensure_ascii=False, indent=1)

    if a.preview:
        pdir = os.path.join(work, "preview")
        shutil.rmtree(pdir, ignore_errors=True)
        if a.stills:
            ts = [float(x) for x in a.stills.split(",")]
        else:  # 8 instantes repartidos + los inicios de cada texto
            ts = sorted({round(dur * i / 8 + 0.3, 2) for i in range(8)})
        run([py, os.path.join(HERE, "scene.py"), a.spec, "--out", pdir, "--quality", "preview",
             "--stills", ",".join(str(t) for t in ts)])
        from compose import contact_sheet
        stills = [(t, os.path.join(pdir, f"still_{t:05.2f}s.png")) for t in ts]
        out = contact_sheet(stills, spec, os.path.join(work, "preview.png"))
        print(f"[make] PREVIEW: {out}")
        print(f"[make] SFX: {os.path.join(pdir, 'sfx_cues.json')}")
        return

    frames = os.path.join(work, "frames")
    if a.fresh:
        shutil.rmtree(frames, ignore_errors=True)
    os.makedirs(frames, exist_ok=True)
    # si el guion cambió desde el último render, no reutilizar frames viejos
    sig = os.path.join(frames, "guion_render.json")
    q = a.quality or spec.get("quality", "draft")
    cur = json.dumps({"spec": spec, "q": q}, sort_keys=True)
    if os.path.exists(sig) and open(sig).read() != cur:
        print("[make] El guion cambió: borro frames anteriores")
        shutil.rmtree(frames)
        os.makedirs(frames)
    with open(sig, "w") as f:
        f.write(cur)

    t0 = time.time()
    with open(os.path.join(work, "render.log"), "a") as log:
        run([py, os.path.join(HERE, "scene.py"), a.spec, "--out", frames, "--quality", q], log)
    print(f"[make] render 3D: {(time.time() - t0) / 60:.1f} min")

    audio = os.path.join(work, "audio.wav")
    run([py, os.path.join(HERE, "audio.py"), "mix", "--cues", os.path.join(frames, "sfx_cues.json"),
         "--spec", a.spec, "--out", audio])

    day = datetime.date.today().isoformat()
    final_dir = os.path.join(a.root, "listos", f"{day}_{slug}")
    os.makedirs(final_dir, exist_ok=True)
    mp4 = os.path.join(final_dir, f"{slug}.mp4")
    from compose import compose
    compose(frames, spec, audio, mp4, os.path.join(final_dir, "miniatura.jpg"))
    shutil.copy(original_spec_path, os.path.join(final_dir, "guion.json"))
    log_path = os.path.join(a.root, "ideas_usadas.md")
    if not os.path.exists(log_path):
        with open(log_path, "w", encoding="utf-8") as f:
            f.write("# Ideas ya renderizadas\n\n| fecha | slug | título |\n|---|---|---|\n")
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(f"| {day} | {slug} | {pub.get('title', spec.get('title', ''))} |\n")
    tags = pub.get("hashtags", ["#shorts", "#animacion3d"])
    with open(os.path.join(final_dir, "publicacion.txt"), "w", encoding="utf-8") as f:
        f.write(f"TÍTULO:\n{pub.get('title', spec.get('title', slug))}\n\n")
        f.write(f"DESCRIPCIÓN:\n{pub.get('description', '')}\n\n{' '.join(tags)}\n")
    size = os.path.getsize(mp4) / 1e6
    print(f"[make] LISTO: {mp4} ({size:.1f} MB, {dur}s) en {(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()
