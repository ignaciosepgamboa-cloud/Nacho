# Formato del guion (JSON)

Un guion describe **todo** el short: escenario, actores, línea de tiempo de acciones, cámara,
textos, música y datos de publicación. `make_short.py` lo convierte en video.

## Coordenadas y encuadre (¡importante!)

- Suelo en `z = 0`. La cámara mira hacia **+Y**; los personajes miran hacia **−Y** (a cámara).
- `x` = izquierda(−)/derecha(+) en pantalla. Un personaje mide ~1.4 m de alto y ~1.1 m de ancho.
- Con la cámara por defecto (`pos [0,-6.8,2.2]`, `lens 45`) el cuadro vertical muestra solo
  **x ≈ −1.5 … +1.5** a la altura de los actores. Mantén a los actores en **|x| ≤ 0.9** (el
  centro de cada uno), o aleja la cámara / baja el `lens`.
- Deja libre el **20 % superior** para el texto (y = 0.2 de la pantalla) y el **20 % inferior**
  (lo tapa la interfaz de YouTube).
- `y` positivo = más lejos de la cámara (fondo). Úsalo para profundidad (ej. un cartel detrás).

## Estructura

```jsonc
{
  "title": "El botón prohibido",        // interno
  "fps": 30,
  "duration": 11,                        // segundos (ideal 8–20; máx 60)
  "seed": 4,                             // cambia parpadeos y música
  "quality": "draft",                    // preview | draft | final (ver SKILL.md)
  "style": { ... },
  "camera": { ... },
  "actors": [ ... ],
  "timeline": [ ... ],
  "texts": [ ... ],
  "music": { ... },
  "sfx_volume": 0.7,
  "thumbnail_t": 5.8,                    // opcional: segundo para la miniatura
  "publish": { "slug": "...", "title": "...", "description": "...", "hashtags": ["#shorts"] }
}
```

### style

| campo | valores | por defecto |
|---|---|---|
| `background` | color hex del fondo | `#F7D9E3` |
| `ground` | color del suelo/ciclorama | igual a background |
| `environment` | `studio` (ciclorama sin horizonte), `floor` (plano infinito), `void` | `studio` |
| `light_intensity` | multiplicador de luces | 1.0 |
| `key_color` / `fill_color` | tinte de luz principal / relleno | cálido / frío |
| `world_strength` | luz ambiental | 0.6 |

Paletas que funcionan (fondo / suelo): celeste `#BDE0FE/#A2D2FF`, rosa `#FFD6E0/#FFC2D1`,
menta `#C7F9CC/#A7E8BD`, lavanda `#E0D7FF/#CDC1FF`, durazno `#FFE5D9/#FFD7BA`,
amarillo `#FFF3B0/#FFE66D`, noche `#22223B/#2B2D42` (con `light_intensity` 1.3).

### camera

```json
{"pos": [0, -6.8, 2.2], "target": [0, 0, 1.0], "lens": 45, "dof": true, "fstop": 4.0, "idle_drift": true}
```
`idle_drift` agrega un vaivén sutil (sensación "handheld"). Primer plano: `lens` 70–90.
Plano general: `lens` 30–35.

### actors

**character** — personaje "frijol" de plastilina con ojos, boca, cejas, mejillas, brazos y pies.
```json
{"id": "bob", "type": "character", "color": "#FFB703", "pos": [0,0,0], "rot": 0, "scale": 1,
 "body": "bean|round|tall|cube", "eyes": "small|normal|big", "material": "clay|glossy|plastic|rubber|metal",
 "hat": "none|party|top|crown|cap|antenna", "hat_color": "#E63946", "cheeks": true, "brows": true,
 "arms": true, "feet": true, "feet_color": "#...", "mouth": "smile", "idle": true}
```
`idle: true` = respiración sutil + parpadeos automáticos (recomendado siempre).
`rot` en grados sobre Z (0 = mira a cámara, 90 = mira a la derecha de la pantalla… aprox).

**prop** — objeto.
```json
{"id": "caja", "type": "prop", "shape": "cube", "color": "#8ECAE6", "size": [1,1,1] , "pos": [0,0,0],
 "material": "plastic|glossy|clay|metal|glass|rubber|emission", "emission": 0}
```
`shape`: `cube, sphere/ball, cylinder, cone, torus/ring, donut (con glaseado "icing"), capsule,
coin, gift (con "ribbon"), button (botón rojo gigante), star, heart, text` (con `"text": "NO"`).
`size` puede ser un número o `[ancho, profundidad, alto]`. El pivote está en la base (apoya en el suelo).

**array** — cuadrícula de piezas animadas en ola (loops hipnóticos).
```json
{"id": "grid", "type": "array", "shape": "cube|sphere|cylinder", "count": [7,7], "spacing": 0.45,
 "colors": ["#FF6B6B","#FFD93D","#6BCB77","#4D96FF"], "material": "plastic",
 "wave": {"mode": "height|bounce|rotate|scale", "pattern": "radial|x|y|diag", "amp": 0.4, "period": 2.0, "freq": 0.35}}
```
Para que el loop sea perfecto: `duration` múltiplo de `period`.

**model** — objeto compuesto por piezas (autos, máquinas, muebles…). Ver `examples/autos/`.
```jsonc
{"id": "frente", "type": "model", "parent": "auto", "color": "#C9CED6", "material": "metal",
 "wireframe": 0.006,            // opcional: modo "plano de diseño" (solo aristas luminosas)
 "parts": [
   {"prim": "superbody", "size": [2.8, 1.05, 0.62], "pos": [0,0,0.52], "exp": [0.42,0.5],
    "nose": 0.72, "tail": 0.95, "taper": 0.72, "cut": [0.42, null],          // carrocería de auto
    "cutout": {"pos": [-0.1,0,1.1], "size": [0.9,0.8,0.5]}},                  // hueco (cabina)
   {"prim": "box|sphere|cylinder|cone|torus|text", "size": [x,y,z], "pos": [x,y,z], "rot": [rx,ry,rz],
    "color": "#hex", "material": "metal", "emission": 3, "bevel": 0.02},
   {"prim": "torus", "radius": 0.215, "tube": 0.095, "pos": [0,0,0.31], "rot": [90,0,0]}  // neumático
 ]}
```
- `pos` de cada pieza = su **centro**, relativo al actor. Las piezas sin `color` usan el del actor
  (y cambian con la acción `color`, p. ej. "pintar" la carrocería).
- `superbody`: superelipsoide alargado en X (frente en +X). `exp` < 0.5 = más cuadrado;
  `nose`/`tail` = altura relativa de capó/cola; `taper` = ancho en los extremos;
  `cut: [xmin, xmax]` deja solo ese tramo → armar la carrocería en paneles que encajan.

**group** — pivote vacío. Los actores con `"parent": "<id>"` se mueven y giran con él (sus `pos`
pasan a ser relativas al padre). Ideal para una tornamesa: el auto entero es un grupo que gira.

### timeline

Cada entrada: `{"t": segundo_inicio, "actor": "id" | "camera" | "sfx", "do": "acción", "dur": s, ...}`.
Las acciones son acumulativas y persistentes (un `move` deja al actor en su destino).
Cada acción dispara un **efecto de sonido automático**; cámbialo con `"sfx": "nombre"`, silencia
con `"sfx": null`, ajusta volumen con `"vol": 0.5`.

**Cualquier actor**

| do | parámetros | sfx auto |
|---|---|---|
| `move` | `to [x,y,z]`, `dur`, `ease` | — |
| `hop` | `to`, `height`, `times`, `dur` (salto desplazándose) | hop + thud |
| `jump` | `height`, `times`, `dur` (en el lugar) | boing + thud |
| `fall` | `from_height` (aparece cayendo y rebota) | whistle_down + bonk×3 |
| `spin` | `angle` (grados), `axis` x/y/z | whoosh |
| `turn` | `angle` absoluto en Z | — |
| `tilt` | `angle`, `axis` (`y` = de lado, `x` = adelante/atrás); ±90 = caerse | thud si ≥80° |
| `squash` | `amount` (0.2–0.5) aplastarse y volver | squeak |
| `wobble` | `amount` gelatina | boing |
| `pop_in` / `pop_out` | aparecer / desaparecer con rebote | pop |
| `fly_in` | `from` [dx,dy,dz] desplazamiento de llegada, `spin`, `land_sfx` — pieza que llega volando y encaja (ensamblado) | whoosh + clunk |
| `show` / `hide` | instantáneo | — |
| `grow` | `to` escala (1 = normal) | slide_up/down |
| `shake` | `amp`, `decay` | rumble |
| `dance` | `bpm`, `height`, `dur` | — |
| `color` | `to` hex (cambio de color, ej. enojarse = rojo) | sparkle |

**Solo personajes**

| do | parámetros |
|---|---|
| `look` | `x` (−1 izq … 1 der), `y` (−1 abajo … 1 arriba) — mueve pupilas |
| `mouth` | `shape`: `smile, open, o, flat, sad, grin` |
| `talk` | `dur`, `rate` — boca abre/cierra + blips tipo "habla de animalito" |
| `blink` | `hold` (seg ojos cerrados) |
| `eyes_closed` | `closed` true/false (persistente) |
| `brow` | `angle`: negativo = enojado/malicioso, positivo = preocupado/sorpresa |
| `wave` | `arm` (`arm_r`/`arm_l`), `dur` saludar |
| `arms_up` / `arms_down` | `angle` (150 = celebrar) |
| `emote` | `symbol` (`!`, `?`, `♥`, `!!`, `zzz`, `$`…), `color`, `dur` — símbolo 3D sobre la cabeza |

**Cámara** (`"actor": "camera"`)

| do | parámetros |
|---|---|
| `move` | `pos`, `target`, `dur`, `ease` |
| `lens` | `to` (zoom suave) |
| `punch_in` | `amount` (1.5–2), `target` [x,y,z], `hold` true/false — zoom cómico rápido |
| `shake` | `amp`, `dur` |
| `orbit` | `angle` grados alrededor del target |
| `follow` | `target_actor`, `offset`, `dur` |

**Efectos especiales**
- `{"t": 7.5, "do": "burst", "at": [x,y,z], "count": 50, "colors": [...], "power": 4}` — confeti.
- `{"t": 8.9, "actor": "sfx", "do": "sfx", "name": "sad_trombone", "vol": 0.8}` — sonido suelto.

`ease`: `linear, in, out, inout, back (se pasa y vuelve), in_back, elastic, bounce`.

### texts

```json
{"text": "NUNCA presiones el *botón rojo* 😳", "start": 0.2, "end": 3.0,
 "pos": "top|upper|center|lower|bottom|0.0-1.0", "size": 92, "style": "classic|yellow|box|dark_box",
 "anim": "pop|fade|slide|pulse|shake|typewriter|none", "upper": false, "max_width": 0.84}
```
`*palabra*` se resalta en otro color. Soporta emojis. Máx ~7 palabras por texto.

### music

- Procedural: `{"mood": "happy|silly|sneaky|chill|epic|mystery|hypnotic", "volume": 0.22, "bpm": 120}`
- Archivo propio: `{"file": "assets/music/mi_tema.mp3", "start": 0, "volume": 0.25}`
  (relativo a la carpeta de la skill o ruta absoluta). Usar solo música libre de derechos.
- Sin música: `"music": null`.

Efectos disponibles (`audio.py demo` los exporta para escucharlos): alarm, blip, boing, bonk,
click, coin, confetti, ding, drumroll, explosion, gulp, honk, hop, huh, magic, pop,
record_scratch, rimshot, rumble, sad_trombone, slide_down, slide_up, sparkle, splat, squeak,
thud, tick, whistle_down, whoosh, whoosh_hit, clunk (pieza que encaja), ratchet (llave de impacto),
spray (pintura), engine_rev (motor V12 acelerando).
Para reemplazar uno por un archivo real: `assets/sfx/<nombre>.wav`.

### voice y narration (narrador / diálogos)

```jsonc
"voice": {
  "provider": "auto",            // auto | elevenlabs | piper | espeak
  "voice_id": "pNInz6obpgDQGcFmaJgB",   // ElevenLabs: id de voz de tu cuenta/biblioteca; Piper: nombre del modelo
  "model": "eleven_multilingual_v2",    // ElevenLabs (habla español natural)
  "stability": 0.4, "similarity": 0.8, "style": 0.35,   // ElevenLabs: menos stability = más expresivo
  "speed": 1.0,                  // 0.8–1.3 (cambia el tempo sin cambiar el tono)
  "volume": 1.0, "gain_db": 0,
  "captions": true,              // subtítulos automáticos de lo que se dice
  "caption_pos": 0.75, "caption_style": "classic", "caption_size": 78, "caption_words": 4,
  "speakers": {                  // voz distinta por personaje
    "bob": {"voice_id": "<id voz aguda>", "stability": 0.3, "espeak_pitch": 75}
  }
},
"narration": [
  {"t": 0.3, "text": "Este es Bob."},                       // narrador
  {"t": 2.0, "text": "¡Yo no fui!", "speaker": "bob"},      // diálogo: Bob mueve la boca
  {"text": "Spoiler: sí fue él.", "caption": false}          // sin "t": va justo después de la anterior
]
```

- Las líneas no se pueden pisar: si una empieza antes de que termine la anterior, se corre.
- Duración real de cada línea: `_trabajo/<slug>/guion_expandido.json` → `_voice_clips`.
  Ajusta las acciones para que el remate visual ocurra **después** de la frase que lo prepara.
- `espeak_voice` (`es-419`, `es`), `espeak_speed`, `espeak_pitch` solo aplican al respaldo espeak.
- Voces ElevenLabs: elige en https://elevenlabs.io/app/voice-library (filtrar por español) y copia
  el *voice ID*. La API key va en `ELEVENLABS_API_KEY` o `assets/elevenlabs_key.txt` (nunca en el guion).
