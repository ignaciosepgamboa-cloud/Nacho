---
name: shorts-3d
description: Crea YouTube Shorts verticales (1080x1920) de animación 3D estilo juguete/plastilina — personajes tiernos con humor (reacciones, caídas, emotes) y loops de objetos hipnóticos — con efectos de sonido, música y textos, renderizados con Blender (bpy) sin interfaz. Úsala cuando el usuario pida ideas o sugerencias de shorts/videos 3D, "hacer un short", "un video como los de bru3D", "un nuevo video para subir", animaciones de personajes 3D o loops satisfying. Deja el video final en videos/listos/ listo para subir.
---

# Shorts 3D (personajes con humor + loops de objetos)

Pipeline completo: **idea → guion JSON → preview → render 3D → audio → textos → MP4 listo**.
Todo es procedural (no necesita internet una vez instalado): personajes, objetos, efectos de
sonido y música se generan por código.

```
.claude/skills/shorts-3d/
├── SKILL.md                      ← este archivo (flujo de trabajo)
├── scripts/
│   ├── setup.sh                  ← instala y verifica dependencias (correr al inicio)
│   ├── make_short.py             ← orquestador: guion → video
│   ├── scene.py                  ← construye y renderiza la escena 3D (Blender/bpy, Cycles CPU)
│   ├── audio.py                  ← 30 efectos + 7 estilos de música sintetizados, mezcla con ducking
│   └── compose.py                ← textos animados con emojis, 1080x1920, H.264 + AAC
├── references/
│   ├── guion-formato.md          ← TODAS las opciones del JSON (actores, acciones, cámara…)
│   └── ideas.md                  ← banco de ideas, fórmulas virales, ganchos, hashtags
├── examples/                     ← guiones completos para copiar y variar
└── assets/fonts|sfx|music        ← fuentes; sfx/música propios opcionales (reemplazan a los sintéticos)
```

## 0. Instalación (una vez por sesión/máquina)

```bash
bash .claude/skills/shorts-3d/scripts/setup.sh
```
Instala ffmpeg, librerías GL, fuente de emojis y `bpy` (Blender 5.x como módulo de Python;
requiere **Python 3.13**; si no está, el script usa `uv` para crear un venv). Termina con un
render de prueba. Si falla, lee el error antes de seguir.

## 1. Sugerir ideas

Cuando el usuario pida sugerencias:
1. Lee `references/ideas.md` y revisa qué ya se hizo: `ls videos/listos/` y `videos/ideas_usadas.md`.
2. Propón **5 ideas** concretas, mezclando humor con personajes y loops. Para cada una:
   título del short, gancho (texto de los primeros 2 s), resumen beat a beat en una línea,
   y por qué engancha. Numéralas para que el usuario elija rápido.
3. No empieces a renderizar hasta que el usuario elija (o diga "elige tú").

## 2. Escribir el guion

1. Copia el ejemplo más parecido de `examples/` a `videos/guiones/<slug>.json`.
2. Consulta `references/guion-formato.md` para las opciones. Reglas clave:
   - Actores en **|x| ≤ 0.9** (el cuadro vertical es angosto) y la cámara por defecto
     `pos [0,-6.8,2.2]`, `target [0,0,1]`, `lens 45`.
   - Estructura temporal: gancho (0–1 s) → setup → tensión → **remate** (~60–75 % del video)
     → reacción final de 2–3 s (o volver al inicio para loop).
   - Cada beat cómico = acción + sonido + (opcional) cámara. Las acciones ya traen sfx
     automáticos; agrega remates con `"actor": "sfx"` (sad_trombone, rimshot, record_scratch…).
   - Textos arriba (`pos: top`), ≤ 7 palabras, con `*palabra clave*` resaltada.
   - Rellena `publish` (slug, título ≤ 60 caracteres con emoji, descripción con pregunta, hashtags).
3. Duración típica 8–15 s (render ≈ 1 min de CPU por segundo de video en calidad `draft`).

## 3. Preview (obligatorio antes del render completo)

```bash
python3 .claude/skills/shorts-3d/scripts/make_short.py videos/guiones/<slug>.json --preview
```
Genera `videos/_trabajo/<slug>/preview.png` (8 instantes con textos) en ~30 s.
**Mira la imagen con Read** y revisa: ¿todos los actores dentro del cuadro? ¿texto legible y
sin tapar caras? ¿se entiende el chiste en los stills? ¿colores con contraste contra el fondo?
Para revisar momentos puntuales: `--stills 2.5,5.8,7.1`. Corrige y repite hasta que esté bien.
Opcional: muestra el preview al usuario si la idea es nueva o arriesgada.

## 4. Render completo

```bash
python3 .claude/skills/shorts-3d/scripts/make_short.py videos/guiones/<slug>.json --quality draft
```
- Córrelo **en segundo plano** (`run_in_background`) — tarda minutos — y avisa al usuario.
- Es **reanudable**: si se corta, vuelve a ejecutarlo y continúa desde el último frame.
  Si cambias el guion, los frames viejos se borran solos.
- Calidades (Cycles CPU, se escalan a 1080x1920 al componer):

| quality | render | samples | tiempo aprox. (4 núcleos) |
|---|---|---|---|
| `preview` | 432x768 | 4 | ~2 s/frame |
| `draft` (por defecto) | 540x960 | 8 | ~6 s/frame → 12 s de video ≈ 35 min |
| `final` | 720x1280 | 12 | ~13 s/frame → 12 s de video ≈ 80 min |

## 5. Verificar y entregar

Al terminar, `make_short.py` deja en `videos/listos/AAAA-MM-DD_<slug>/`:
`<slug>.mp4` (el video), `miniatura.jpg`, `publicacion.txt` (título, descripción, hashtags) y
`guion.json`.

Antes de decir que está listo:
1. Revisa la miniatura con Read y extrae 3–4 frames del MP4 para mirarlos:
   `ffmpeg -v error -ss 5 -i video.mp4 -frames:v 1 /tmp/f.png`.
2. Comprueba que el audio no esté vacío ni saturado:
   `ffmpeg -i video.mp4 -af volumedetect -f null - 2>&1 | grep -E "mean|max"` (mean ≈ −20…−12 dB, max ≤ −0.5 dB).
3. Agrega una línea a `videos/ideas_usadas.md` (fecha, slug, formato) para no repetir.
4. Si el repo es git: `git add videos/listos/<carpeta> videos/guiones videos/ideas_usadas.md`,
   commit y push (los MP4 pesan 3–10 MB). `videos/_trabajo/` está en `.gitignore`.
5. Entrega al usuario la ruta del MP4 y el contenido de `publicacion.txt`; si la herramienta
   `SendUserFile` está disponible, envía el MP4 y la miniatura.

## Estilo visual (consistencia del canal)

- Look "toy / clay": colores saturados pastel, fondo ciclorama sin horizonte del mismo tono,
  luz de estudio suave (key cálida, fill fría, rim), AgX Punchy, DOF suave.
- Personajes: cuerpo frijol, ojos grandes con brillo, mejillas rosadas, brazos y pies cortos.
  Un personaje "protagonista" recurrente (mismo color/sombrero) ayuda a crear marca.
- Animación cartoon: anticipación (squash) antes de saltar, rebote al aterrizar, `ease: back`
  en movimientos, pausas de 0.3–0.6 s antes del remate.
- Contraste: el color del personaje debe diferenciarse del fondo (no amarillo sobre amarillo).

## Problemas comunes

- **Actor fuera de cuadro** → bajar |x|, o `camera.lens` 35–40, o alejar `pos` y.
- **Texto tapa al personaje** → subir la cámara (`target` z más bajo) o `pos: 0.15`.
- **Render muy lento** → `quality: preview` para probar, bajar `duration`, menos `count` en arrays/burst.
- **Emojis no salen en el texto** → instalar `fonts-noto-color-emoji` (setup.sh lo hace).
- **`libEGL.so.1` / errores GL** → correr setup.sh (instala libegl1/libgl1).
- **Python ≠ 3.13** → setup.sh crea `.claude/skills/shorts-3d/.venv`; usa ese python.
- **Música o sfx propios**: deja el archivo en `assets/music/` o `assets/sfx/<nombre>.wav`
  (solo audio libre de derechos, p. ej. YouTube Audio Library, Pixabay Music).

No copies personajes, nombres, música o escenas de otros canales o marcas: inspírate en el
*formato* (personajes 3D tiernos + humor visual + loops), pero crea personajes y chistes propios.
