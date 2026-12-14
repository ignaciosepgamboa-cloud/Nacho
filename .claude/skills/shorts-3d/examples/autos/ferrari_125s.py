"""Plantilla de la serie "¿Sabías cómo se creó…?": genera el guion del Ferrari 125 S (1947).

Uso:  python3 examples/autos/ferrari_125s.py <RAIZ>/guiones/como-se-creo-ferrari-125s.json

Para otro auto: copia este archivo, cambia proporciones de la carrocería (BODY: largo, ancho,
alto, exp = qué tan cuadrada, nose/tail/taper), ruedas (WX, WY, WR), colores, piezas propias del
modelo (alerones, faros, motor trasero, etc.), los textos con datos VERIFICADOS y "publish".
No uses logos ni emblemas de marca: el auto debe ser una versión estilizada tipo juguete.
"""
import json, sys
SILVER = "#C9CED6"; RED = "#C8102E"; DARK = "#2B2D33"; TAN = "#B5835A"
L, W, H, BZ = 2.8, 1.05, 0.62, 0.52          # carrocería: largo, ancho, alto, altura del centro
BODY = {"prim": "superbody", "size": [L, W, H], "pos": [0, 0, BZ], "exp": [0.42, 0.5],
        "nose": 0.72, "tail": 0.95, "taper": 0.72, "subdiv": 1}
WX, WY, WR = 0.95, 0.56, 0.31                 # ruedas: x eje, y trocha, radio

def panel(cut, extra=None):
    b = dict(BODY, cut=cut)
    if extra: b.update(extra)
    return b

def wheel(x, y):
    return {"id": f"rueda_{'d' if x>0 else 't'}{'i' if y>0 else 'd'}", "type": "model", "parent": "auto",
            "color": DARK, "material": "rubber", "pos": [x, y, 0],
            "parts": [
              {"prim": "torus", "radius": 0.215, "tube": 0.095, "pos": [0, 0, WR], "rot": [90, 0, 0]},
              {"prim": "cylinder", "size": [0.4, 0.4, 0.1], "pos": [0, 0, WR], "rot": [90, 0, 0], "color": "#D9DDE3", "material": "metal"},
              {"prim": "cylinder", "size": [0.12, 0.12, 0.14], "pos": [0, 0, WR], "rot": [90, 0, 0], "color": "#FFC53D", "material": "metal"}]}

actors = [
  {"id": "base", "type": "prop", "shape": "cylinder", "size": [3.3, 3.3, 0.1], "color": "#2E3340", "material": "plastic", "pos": [0, 0.3, 0]},
  {"id": "auto", "type": "group", "pos": [0, 0.3, 0.1], "rot": -32},
  {"id": "plano", "type": "model", "parent": "auto", "wireframe": 0.006, "color": "#3FA9F5", "emission": 2.5,
   "parts": [dict(BODY, seg=28, ring=14, subdiv=0)] + [{"prim": "torus", "radius": 0.215, "tube": 0.095, "pos": [x, y, WR], "rot": [90, 0, 0]}
                      for x in (WX, -WX) for y in (WY, -WY)]},
  {"id": "chasis", "type": "model", "parent": "auto", "color": "#5C6370", "material": "metal",
   "parts": [{"prim": "cylinder", "size": [0.07, 0.07, 2.3], "pos": [0, y, 0.33], "rot": [0, 90, 0]} for y in (0.32, -0.32)]
          + [{"prim": "cylinder", "size": [0.06, 0.06, 0.66], "pos": [x, 0, 0.33], "rot": [90, 0, 0]} for x in (-1.05, -0.3, 0.45, 1.05)]
          + [{"prim": "cylinder", "size": [0.05, 0.05, 1.12], "pos": [x, 0, WR], "rot": [90, 0, 0], "color": "#3A3F48", "material": "metal"} for x in (WX, -WX)]},
  {"id": "motor", "type": "model", "parent": "auto", "color": "#AEB4BD", "material": "metal", "pos": [0.78, 0, 0],
   "parts": [{"prim": "box", "size": [0.62, 0.3, 0.2], "pos": [0, 0, 0.5]},
             {"prim": "box", "size": [0.6, 0.11, 0.08], "pos": [0, 0.11, 0.64], "rot": [-28, 0, 0], "color": "#D62828", "material": "glossy"},
             {"prim": "box", "size": [0.6, 0.11, 0.08], "pos": [0, -0.11, 0.64], "rot": [28, 0, 0], "color": "#D62828", "material": "glossy"}]
          + [{"prim": "cylinder", "size": [0.045, 0.045, 0.1], "pos": [-0.25 + i * 0.1, 0, 0.7], "color": "#E9ECEF", "material": "metal"} for i in range(6)]},
  wheel(WX, WY), wheel(WX, -WY), wheel(-WX, WY), wheel(-WX, -WY),
  {"id": "asientos", "type": "model", "parent": "auto", "color": TAN, "material": "clay",
   "parts": [p for y in (0.2, -0.2) for p in (
       {"prim": "box", "size": [0.32, 0.3, 0.1], "pos": [-0.22, y, 0.66], "bevel": 0.04},
       {"prim": "box", "size": [0.1, 0.3, 0.34], "pos": [-0.4, y, 0.82], "rot": [0, -12, 0], "bevel": 0.04})]},
  {"id": "volante", "type": "model", "parent": "auto", "color": "#1C1C1C", "material": "plastic",
   "parts": [{"prim": "torus", "radius": 0.11, "tube": 0.014, "pos": [0.06, -0.2, 0.92], "rot": [0, 65, 0]},
             {"prim": "cylinder", "size": [0.03, 0.03, 0.34], "pos": [0.18, -0.2, 0.82], "rot": [0, 65, 0]}]},
  {"id": "cola", "type": "model", "parent": "auto", "color": SILVER, "material": "metal",
   "parts": [panel([None, -0.62])] + [{"prim": "cylinder", "size": [0.08, 0.08, 0.22], "pos": [-1.42, y, 0.36], "rot": [0, 90, 0], "color": "#E9ECEF", "material": "metal"} for y in (0.25, -0.25)]},
  {"id": "centro", "type": "model", "parent": "auto", "color": SILVER, "material": "metal",
   "parts": [panel([-0.62, 0.42], {"cutout": {"pos": [-0.12, 0, 1.08], "size": [0.95, 0.82, 0.5]}}),
             {"prim": "cylinder", "size": [0.34, 0.34, 0.02], "pos": [-0.05, -0.52, 0.6], "rot": [90, 0, 0], "color": "#FFFFFF", "material": "clay"},
             {"prim": "text", "text": "125", "size": [0.16, 0.1, 0.1], "pos": [-0.05, -0.535, 0.6], "color": "#111111", "material": "plastic"}]},
  {"id": "frente", "type": "model", "parent": "auto", "color": SILVER, "material": "metal",
   "parts": [panel([0.42, None])] + [{"prim": "sphere", "size": [0.15, 0.15, 0.15], "pos": [1.1, y, 0.68], "color": "#FFF6D5", "material": "emission", "emission": 3} for y in (0.27, -0.27)]
            + [{"prim": "sphere", "size": [0.05, 0.36, 0.16], "pos": [1.38, 0, 0.5], "color": "#141414", "material": "plastic"}]},
  {"id": "parabrisas", "type": "model", "parent": "auto", "color": "#BFE3F5", "material": "glass",
   "parts": [{"prim": "box", "size": [0.025, 0.78, 0.2], "pos": [0.33, 0, 0.97], "rot": [0, -22, 0], "bevel": 0.01}]},
  {"id": "anio", "type": "prop", "shape": "text", "text": "1947", "color": "#FFC53D", "material": "metal", "size": [1.1, 0.5, 0.5], "pos": [0, 1.6, 0.85]},
]

PANELS = ["cola", "centro", "frente"]
PARTS_ORDER = ["parabrisas", "frente", "centro", "cola", "volante", "asientos", "rueda_ti", "rueda_td", "rueda_di", "rueda_dd", "motor", "chasis"]
tl = []
A = lambda **k: tl.append(k)
# 0) gancho: auto terminado, rojo, girando
for p in PANELS:
    A(t=0.0, actor=p, do="color", to=RED, dur=0.01, sfx=None)
A(t=0.0, actor="plano", do="hide")
A(t=0.0, actor="anio", do="hide")
A(t=0.0, actor="auto", do="spin", angle=50, dur=2.8, ease="out", sfx=None)
A(t=0.25, actor="sfx", do="sfx", name="engine_rev", vol=0.8)
# 1) se desarma
for i, p in enumerate(PARTS_ORDER):
    A(t=2.8 + i * 0.06, actor=p, do="pop_out", dur=0.25, sfx="pop" if i % 3 == 0 else None, vol=0.4)
for p in PANELS:
    A(t=3.8, actor=p, do="color", to=SILVER, dur=0.01, sfx=None)
A(t=3.0, actor="auto", do="turn", angle=-32, dur=0.6)   # vuelve a la vista 3/4
A(t=3.1, actor="anio", do="pop_in", dur=0.4)
A(t=5.5, actor="anio", do="pop_out", dur=0.3)
# 2) diseño (plano luminoso)
A(t=5.9, actor="plano", do="pop_in", dur=0.5, sfx="magic")
A(t=8.3, actor="plano", do="pop_out", dur=0.3, sfx=None)
# 3) chasis
A(t=8.6, actor="chasis", do="fly_in", **{"from": [0, 0, 3.0]}, dur=0.8)
A(t=9.6, actor="sfx", do="sfx", name="ratchet", vol=0.6)
# 4) motor (zoom)
A(t=11.0, actor="camera", do="punch_in", amount=1.45, dur=0.4, target=[0.62, -0.1, 0.6], sfx=None)
A(t=11.2, actor="motor", do="fly_in", **{"from": [0, 0, 2.6]}, dur=0.8, spin=90)
A(t=12.3, actor="sfx", do="sfx", name="ratchet", vol=0.6)
A(t=13.5, actor="camera", do="move", pos=[0, -7.4, 3.0], target=[0, 0.3, 0.75], dur=0.5, sfx=None)
A(t=13.5, actor="camera", do="lens", to=46, dur=0.5)
# 5) ruedas, asientos, volante
for i, (w, fy) in enumerate([("rueda_dd", -2), ("rueda_td", -2), ("rueda_di", 2), ("rueda_ti", 2)]):
    A(t=14.0 + i * 0.3, actor=w, do="fly_in", **{"from": [0, fy, 0.6]}, dur=0.5, spin=0)
A(t=15.4, actor="asientos", do="fly_in", **{"from": [0, 0, 2.2]}, dur=0.6)
A(t=15.9, actor="volante", do="fly_in", **{"from": [0, 0, 1.8]}, dur=0.5, land_sfx="click")
# 6) carrocería hecha a mano
A(t=16.8, actor="cola", do="fly_in", **{"from": [-2.6, 0, 0.6]}, dur=0.6)
A(t=17.4, actor="centro", do="fly_in", **{"from": [0, 0, 2.6]}, dur=0.6)
A(t=18.0, actor="frente", do="fly_in", **{"from": [2.6, 0, 0.6]}, dur=0.6)
A(t=18.7, actor="parabrisas", do="fly_in", **{"from": [0, 0, 1.6]}, dur=0.5, land_sfx="click")
A(t=19.2, actor="sfx", do="sfx", name="ratchet", vol=0.5)
# 7) pintura rojo carrera
for p in PANELS:
    A(t=19.9, actor=p, do="color", to=RED, dur=1.4, sfx=None)
A(t=19.9, actor="sfx", do="sfx", name="spray", vol=0.7)
A(t=21.3, actor="sfx", do="sfx", name="sparkle", vol=0.6)
# 8) debut + vuelta final
A(t=22.4, actor="sfx", do="sfx", name="engine_rev", vol=0.9)
A(t=22.6, actor="auto", do="spin", angle=360, dur=2.4, ease="inout", sfx=None)
A(t=22.6, actor="camera", do="shake", amp=0.04, dur=1.6, sfx=None)
A(t=23.0, do="burst", at=[0, 0.3, 1.6], count=60, power=4.5)
A(t=25.0, actor="auto", do="spin", angle=25, dur=2.0, ease="out", sfx=None)

texts = [
  {"text": "¿Sabías cómo se creó el *Ferrari*? 🏎️", "start": 0.0, "end": 2.8},
  {"text": "1947: nace el *125 S*, el primer auto con el nombre Ferrari", "start": 3.0, "end": 5.8, "size": 78},
  {"text": "Todo empezó con el *diseño* ✏️", "start": 5.9, "end": 8.4},
  {"text": "Paso 1: un *chasis* de tubos de acero", "start": 8.5, "end": 11.0},
  {"text": "Paso 2: un *motor V12* de solo 1,5 litros", "start": 11.0, "end": 13.8},
  {"text": "Lo diseñó Gioachino Colombo", "start": 12.2, "end": 13.8, "pos": 0.72, "size": 62, "style": "dark_box", "anim": "slide"},
  {"text": "Paso 3: *ruedas*, asientos y volante", "start": 13.9, "end": 16.6},
  {"text": "Paso 4: la *carrocería*, hecha a mano 🔨", "start": 16.7, "end": 19.7},
  {"text": "Paso 5: pintura *rojo carrera* 🇮🇹", "start": 19.8, "end": 22.3},
  {"text": "Debutó el *11 de mayo de 1947* 🏁", "start": 22.4, "end": 24.6},
  {"text": "¿Qué auto armamos después? 👇", "start": 24.7, "end": 27.0, "anim": "pulse"},
]
for t in texts:
    t.setdefault("pos", 0.16); t.setdefault("size", 82)

spec = {
  "title": "¿Sabías cómo se creó el Ferrari? (125 S)",
  "fps": 24, "duration": 27, "seed": 11,
  "style": {"background": "#E9E4DC", "ground": "#DCD5CA", "environment": "studio", "light_intensity": 1.05},
  "camera": {"pos": [0, -7.4, 3.0], "target": [0, 0.3, 0.75], "lens": 46, "fstop": 5.6},
  "actors": actors, "timeline": tl, "texts": texts,
  "music": {"mood": "epic", "volume": 0.2, "bpm": 120},
  "sfx_volume": 0.75, "thumbnail_t": 21.8,
  "publish": {"slug": "como-se-creo-ferrari-125s",
              "title": "¿Sabías cómo se creó el primer Ferrari? 🏎️ #shorts",
              "description": "El 125 S de 1947, armado pieza por pieza: chasis de tubos de acero, motor V12 de 1,5 litros diseñado por Gioachino Colombo y carrocería hecha a mano. ¿Qué auto armamos después? 👇",
              "hashtags": ["#shorts", "#ferrari", "#autos", "#historia", "#animacion3d", "#sabiasque"]}
}
out = sys.argv[1]
json.dump(spec, open(out, "w"), ensure_ascii=False, indent=1)
print("ok", out, len(tl), "acciones")
