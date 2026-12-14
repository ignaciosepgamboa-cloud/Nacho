# Banco de ideas y fórmulas para Shorts 3D

Dos familias, como el canal de referencia: **personajes con humor** y **loops de objetos**.
Usa esto para proponer ideas al usuario; mezcla, adapta a fechas/tendencias y evita repetir
ideas ya hechas (revisa `videos/listos/*/guion.json` y `videos/ideas_usadas.md`).

## Reglas que hacen funcionar un Short

1. **Gancho en el primer segundo**: algo ya se está moviendo en el frame 1 + texto que plantea
   una pregunta o una regla ("NUNCA presiones…", "¿Cuál elegirías?", "POV: …").
2. **Una sola idea**, 8–15 s. Setup (0–3 s) → tensión (3–6 s) → remate (6–9 s) → reacción/loop.
3. **Remate visual y sonoro**: el chiste se cuenta con acción + efecto (sad_trombone, rimshot,
   record_scratch, bonk, confeti). La cámara acompaña (`punch_in`, `shake`).
4. **Reacciones exageradas**: squash & stretch, emote `!`/`?`, cambio de color, ojos/cejas.
5. **Loop**: si el último frame se parece al primero, la gente lo ve dos veces (sube retención).
6. **Texto corto** arriba, máx. 7 palabras, con *palabra clave* resaltada.
7. **Pregunta en la descripción** para comentarios ("¿Tú lo habrías presionado?").

## Formatos de humor con personajes (plantillas)

| Formato | Estructura | Acciones clave |
|---|---|---|
| **El botón prohibido** | cartel "NO" → duda → lo presiona → caos | look, emote ?, squash botón, alarm, shake, tilt 90 |
| **POV: eres el último** | fila de personajes; todos saltan menos uno, que se cae | hop en secuencia, fall, sad_trombone |
| **Expectativa vs realidad** | texto "Expectativa" pose heroica / "Realidad" tropieza | arms_up, grow, spin; luego tilt, bonk |
| **El que llega tarde** | grupo baila sincronizado; uno entra corriendo y choca | dance, move rápido, shake, record_scratch |
| **Regalo sorpresa** | caja aparece, personaje emocionado, sale algo absurdo | fall gift, wobble, pop_out caja, pop_in sorpresa |
| **Comparación de tamaños** | personaje chico intimida a uno gigante | grow, brow -20, talk, punch_in, huh |
| **El ladrón de donas** | dona en el centro; dos personajes la miran; uno la toma a escondidas | look alternado, move lento, music sneaky |
| **Cuando dices algo en clase** | personaje habla (blips), todos giran a mirarlo | talk, turn, look, punch_in, silencio |
| **El copión** | uno hace un movimiento, otro lo imita mal | jump/spin vs tilt/fall |
| **Nivel 1 vs Nivel 100** | mismo reto: el nivel 1 fracasa, el 100 lo hace épico | hop, fall, spin 720, burst |
| **¿Cuál elegirías?** | 2–3 objetos (moneda, regalo, botón); personaje duda y elige el peor | pop_in, look, emote ?, color |
| **Lunes por la mañana** | personaje dormido (eyes_closed, emote zzz), alarma, cae | alarm, jump, tilt |
| **El que no entiende el chiste** | todos ríen (jump repetido), uno con emote ? | jump times 3, emote ?, huh |
| **Cumpleaños** | gorros de fiesta, torta (cilindro + donut), confeti | hat party, burst, ding |

Variaciones que renuevan un formato: cambiar personaje (color/sombrero), objeto central
(botón → palanca/dona/moneda), lugar (paleta noche, día), giro final distinto.

## Formatos con narrador (voz en off)

| Formato | Cómo usar la voz |
|---|---|
| **Storytime absurdo** | narrador serio tipo documental ("Este es Bob. Bob tenía un sueño…") contrastando con un desastre visual |
| **Documental de naturaleza** | voz susurrada estilo safari observando a los personajes como animales ("El frijol amarillo acecha a su presa: una dona") |
| **Diálogo de 2 personajes** | `speaker` distinto para cada uno con voces contrastantes (grave vs aguda); boca sincronizada |
| **Dato curioso + demostración** | narrador explica algo simple ("¿Sabías que…?") y los personajes lo actúan de forma exagerada |
| **Narrador que se equivoca** | el narrador anuncia algo y la animación hace lo contrario; el personaje mira a cámara (`look` y=0, `punch_in`) |

Reglas: primera frase ≤ 1.5 s y con gancho; 2–4 frases en total; el remate visual llega
**después** de la frase que lo prepara, seguido de silencio + efecto.

## Serie "¿Sabías cómo se creó…?" (autos famosos armados pieza por pieza)

Plantilla: `examples/autos/ferrari_125s.py` (genera el guion; copiar y adaptar por modelo).
Estructura (~25 s): gancho con el auto terminado girando → se desarma → año/dato de origen →
plano de diseño (wireframe) → chasis → motor (zoom) → ruedas/interior → carrocería por paneles
(en metal sin pintar) → pintura del color icónico → vuelta final + confeti → "¿Qué auto armamos después? 👇".

Reglas: datos **verificados con búsqueda web** antes de escribir textos (año, motor, diseñador,
debut); si un dato no se confirma, no se dice. Nada de logos/emblemas de marca: auto estilizado tipo juguete.
Nombrar la marca en textos/títulos es correcto (es contenido informativo).

Próximos modelos sugeridos (cada uno con su "pieza estrella"):
| Auto | Forma | Pieza/dato estrella a verificar |
|---|---|---|
| VW Escarabajo | redondo, capó trasero | motor trasero refrigerado por aire |
| Ford Modelo T | alto, cuadrado, ruedas finas | línea de montaje en serie |
| Mini clásico | caja pequeña, ruedas en las esquinas | motor transversal para ganar espacio |
| Lamborghini Countach | cuña plana | puertas de tijera |
| DeLorean DMC-12 | cuña, acero inoxidable sin pintar | puertas de ala de gaviota |
| Porsche 911 | lágrima, faros redondos | motor bóxer trasero |
| Ford Mustang 1964 | capó largo, cola corta | "pony car" |
| Fiat 500 (1957) | burbuja diminuta | techo de lona |
| Tesla Model S | sedán liso | batería plana en el piso (sin motor de combustión) |
| Bugatti Veyron | redondeado ancho | motor W16 |

## Loops de objetos (satisfying / hipnóticos)

| Idea | Cómo hacerlo |
|---|---|
| **Ola de cubos** | `array` 7×7, `wave` height radial, cámara alta; girar el array con `spin` 360 `ease: linear` durante todo el video (ver `examples/ola_hipnotica_loop.json`) |
| **Pulso de esferas** | `array` spheres, mode scale, pattern diag, paleta pastel |
| **Torre que se apila** | props `cube` con `fall` escalonado (t = 0.4·i), `burst` al final, todo `pop_out` y repetir |
| **Dominó de colores** | fila de props `cube` delgados con `tilt` 90 escalonado (t = 0.12·i), sfx click |
| **Monedas que llueven** | 15 props `coin` con `fall` y `spin`, sfx coin |
| **Donas en carrusel** | donuts en círculo sobre un prop base; `spin` 360 lineal de cada una (loop perfecto) |
| **Botón → transformación** | botón presionado; un objeto cambia de forma/color en ciclo (color, grow, spin) |
| **Gelatina** | prop `cube` material glossy, `wobble` repetidos al ritmo de la música |

Para loops: preferir `spin` del objeto antes que `orbit` de la cámara (con `orbit` se ve el borde
del ciclorama). `duration` = múltiplo del `period`/ritmo, la cámara vuelve a su posición inicial,
música `hypnotic` o `chill`, texto mínimo o ninguno ("espera al final…", "¿cuántas veces lo viste?").

## Ganchos de texto que funcionan

- "NUNCA hagas esto…" / "No lo presiones" / "Espera el final 😳"
- "POV: eres el ___" / "Cuando ___" / "Nadie: / Yo:"
- "Nivel 1 vs Nivel 100" / "Expectativa vs Realidad"
- "¿Cuál elegirías? 👇" / "¿Lo viste? 👀"
- "Él solo quería ___" / "Se lo advertimos 💀"

## Títulos / descripción / hashtags

- Título ≤ 60 caracteres, con emoji y misterio: "Nunca presiones el botón rojo 😳 #shorts".
- Descripción: 1 línea + pregunta + 3–5 hashtags (`#shorts #animacion3d #humor #blender #satisfying`).
- Variar hashtags según formato (`#satisfying #loop #asmr` para loops).
