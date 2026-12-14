"""Construye y renderiza una escena 3D estilo "toy/clay" a partir de un guion JSON.

Uso (lo llama make_short.py, pero también funciona solo):
    python3 scene.py guion.json --out carpeta_frames [--quality preview|final] [--stills 0,2.5,6]

Escribe:
    carpeta_frames/frame_0001.png ...   (o still_XXXX.png con --stills)
    carpeta_frames/sfx_cues.json         (efectos de sonido automáticos + manuales)

Convenciones: el suelo está en z=0, la cámara mira hacia +Y, los personajes miran hacia -Y
(hacia la cámara). Unidades en metros; un personaje mide ~1.4 de alto.
"""
import argparse
import json
import math
import os
import random
import sys

import bpy

# --------------------------------------------------------------------------- utilidades


def hex_to_lin(h, alpha=1.0):
    h = h.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]

    def s2l(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (*[s2l(c) for c in rgb], alpha)


def lerp(a, b, t):
    return a + (b - a) * t


def vlerp(a, b, t):
    return [lerp(x, y, t) for x, y in zip(a, b)]


def clamp01(x):
    return max(0.0, min(1.0, x))


def ease(name, t):
    t = clamp01(t)
    if name in (None, "linear"):
        return t
    if name == "in":
        return t * t * t
    if name == "out":
        return 1 - (1 - t) ** 3
    if name == "inout":
        return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2
    if name == "back":  # sobrepasa y vuelve (cartoon)
        c1, c3 = 1.70158, 2.70158
        return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2
    if name == "in_back":
        c1, c3 = 1.70158, 2.70158
        return c3 * t ** 3 - c1 * t ** 2
    if name == "elastic":
        if t in (0, 1):
            return t
        return 2 ** (-10 * t) * math.sin((t * 10 - 0.75) * (2 * math.pi) / 3) + 1
    if name == "bounce":
        n1, d1 = 7.5625, 2.75
        if t < 1 / d1:
            return n1 * t * t
        if t < 2 / d1:
            t -= 1.5 / d1
            return n1 * t * t + 0.75
        if t < 2.5 / d1:
            t -= 2.25 / d1
            return n1 * t * t + 0.9375
        t -= 2.625 / d1
        return n1 * t * t + 0.984375
    return t


def noise1(seed, t):
    """Ruido suave determinista (suma de senos)."""
    return (math.sin(t * 13.1 + seed * 1.7) * 0.5 + math.sin(t * 29.3 + seed * 3.1) * 0.3
            + math.sin(t * 47.9 + seed * 5.3) * 0.2)


SYMBOL_FONT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "fonts",
                                           "DejaVuSans-Bold.ttf"))

# --------------------------------------------------------------------------- materiales

_MATS = {}


def make_material(name, color, kind="clay", emission=0.0):
    key = (color, kind, emission)
    if key in _MATS:
        return _MATS[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    col = hex_to_lin(color)
    bsdf.inputs["Base Color"].default_value = col
    rough = {"clay": 0.55, "glossy": 0.25, "plastic": 0.35, "metal": 0.25, "glass": 0.02,
             "emission": 0.5, "rubber": 0.8}.get(kind, 0.5)
    bsdf.inputs["Roughness"].default_value = rough
    if kind == "metal":
        bsdf.inputs["Metallic"].default_value = 1.0
    if kind in ("glossy", "plastic"):
        try:
            bsdf.inputs["Coat Weight"].default_value = 0.6 if kind == "glossy" else 0.3
            bsdf.inputs["Coat Roughness"].default_value = 0.08
        except KeyError:
            pass
    if kind == "glass":
        bsdf.inputs["Transmission Weight"].default_value = 1.0
        bsdf.inputs["IOR"].default_value = 1.45
    if kind == "clay":
        try:
            bsdf.inputs["Subsurface Weight"].default_value = 0.08
            bsdf.inputs["Subsurface Radius"].default_value = (0.3, 0.15, 0.1)
            bsdf.inputs["Subsurface Scale"].default_value = 0.05
        except KeyError:
            pass
    if kind == "emission" or emission > 0:
        bsdf.inputs["Emission Color"].default_value = col
        bsdf.inputs["Emission Strength"].default_value = emission or 3.0
    _MATS[key] = m
    return m


def set_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def smooth(obj, subdiv=1):
    for p in obj.data.polygons:
        p.use_smooth = True
    if subdiv:
        mod = obj.modifiers.new("subd", "SUBSURF")
        mod.levels = subdiv
        mod.render_levels = subdiv


def bevel(obj, width=0.04, segments=4):
    mod = obj.modifiers.new("bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    for p in obj.data.polygons:
        p.use_smooth = True
    try:
        obj.data.shade_smooth_by_angle()  # Blender >= 4.1
    except Exception:
        pass


def link(obj, parent=None):
    if obj.name not in bpy.context.scene.collection.objects:
        try:
            bpy.context.scene.collection.objects.link(obj)
        except RuntimeError:
            pass
    if parent is not None:
        obj.parent = parent
    return obj


def empty(name, parent=None, loc=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.2
    link(e, parent)
    e.location = loc
    return e


def active_obj():
    return bpy.context.view_layer.objects.active


def prim(kind, name, parent=None, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), **kw):
    ops = {
        "sphere": lambda: bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1),
        "ico": lambda: bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1),
        "cube": lambda: bpy.ops.mesh.primitive_cube_add(size=2),
        "cylinder": lambda: bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1, depth=2),
        "cone": lambda: bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=1, radius2=kw.get("r2", 0), depth=2),
        "torus": lambda: bpy.ops.mesh.primitive_torus_add(major_radius=1, minor_radius=kw.get("minor", 0.35),
                                                          major_segments=64, minor_segments=24),
        "plane": lambda: bpy.ops.mesh.primitive_plane_add(size=2),
    }
    ops[kind]()
    o = active_obj()
    o.name = name
    o.location = loc
    o.scale = scale
    o.rotation_euler = rot
    if parent is not None:
        o.parent = parent
    return o


def text_obj(name, body, parent=None, size=0.5, extrude=0.06, font_path=None):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = extrude
    cu.bevel_depth = 0.015
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    if font_path and os.path.exists(font_path):
        try:
            cu.font = bpy.data.fonts.load(font_path)
        except Exception:
            pass
    o = bpy.data.objects.new(name, cu)
    link(o, parent)
    o.rotation_euler = (math.radians(90), 0, 0)  # de pie, mirando a -Y
    return o


def arc_curve(name, parent, width, depth, thickness, loc):
    """Arco (sonrisa/tristeza) hecho con una curva con grosor."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = thickness
    cu.bevel_resolution = 6
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    n = 16
    sp.points.add(n - 1)
    for i in range(n):
        u = i / (n - 1) * 2 - 1
        sp.points[i].co = (u * width / 2, 0, -depth * (1 - u * u), 1)
    o = bpy.data.objects.new(name, cu)
    link(o, parent)
    o.location = loc
    return o


# --------------------------------------------------------------------------- escenario


def build_stage(style):
    bg = style.get("background", "#F7D9E3")
    ground = style.get("ground", bg)
    world = bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    world.use_nodes = True
    bgn = world.node_tree.nodes["Background"]
    bgn.inputs["Color"].default_value = hex_to_lin(bg)
    bgn.inputs["Strength"].default_value = style.get("world_strength", 0.6)

    env = style.get("environment", "studio")
    if env in ("studio", "cyclorama"):
        # Ciclorama: suelo que se curva hasta una pared, sin horizonte visible
        verts, faces = [], []
        prof = []
        R = 4.0
        for i in range(0, 13):
            prof.append((0, -30 + i * 2.5, 0))
        for i in range(1, 17):
            a = i / 16 * (math.pi / 2)
            prof.append((0, 0 + R * math.sin(a), R - R * math.cos(a)))
        for i in range(1, 8):
            prof.append((0, R, R + i * 3))
        prof = [(x, y + 6, z) for x, y, z in prof]
        W = 40
        for x in (-W, W):
            for p in prof:
                verts.append((x, p[1], p[2]))
        n = len(prof)
        for i in range(n - 1):
            faces.append((i, i + 1, n + i + 1, n + i))
        me = bpy.data.meshes.new("cyc")
        me.from_pydata(verts, [], faces)
        o = bpy.data.objects.new("cyclorama", me)
        link(o)
        for p in me.polygons:
            p.use_smooth = True
        set_mat(o, make_material("ground", ground, "clay"))
    elif env == "floor":
        o = prim("plane", "floor", scale=(60, 60, 1))
        set_mat(o, make_material("ground", ground, "clay"))
    # env == "void": solo color de fondo

    # Iluminación suave de estudio (key + fill + rim)
    def area(name, loc, rot, energy, size, color="#FFFFFF"):
        d = bpy.data.lights.new(name, "AREA")
        d.energy = energy
        d.size = size
        d.color = hex_to_lin(color)[:3]
        o = bpy.data.objects.new(name, d)
        link(o)
        o.location = loc
        o.rotation_euler = [math.radians(r) for r in rot]
        return o

    k = style.get("light_intensity", 1.0)
    area("key", (-4, -5, 7), (50, 0, -35), 1400 * k, 6, style.get("key_color", "#FFF4E6"))
    area("fill", (5, -4, 3), (70, 0, 50), 500 * k, 6, style.get("fill_color", "#E6F0FF"))
    area("rim", (0, 6, 6), (-55, 0, 180), 700 * k, 4)


# --------------------------------------------------------------------------- actores


class Actor:
    def __init__(self, spec):
        self.spec = spec
        self.id = spec["id"]
        self.root = None
        self.squash = None
        self.mats = []  # materiales cuyo color puede animarse
        self.base_pos = list(spec.get("pos", [0, 0, 0]))
        self.base_rot = float(spec.get("rot", 0))
        self.base_scale = float(spec.get("scale", 1))
        self.height = 1.0
        self.visible_from_start = spec.get("visible", True)

    # estado neutro para cada frame
    def neutral(self):
        return {
            "pos": list(self.base_pos), "rot": [0.0, 0.0, self.base_rot], "scale": self.base_scale,
            "sq": [1.0, 1.0, 1.0], "vis": 1.0 if self.visible_from_start else 0.0,
            "look": [0.0, 0.0], "mouth": self.spec.get("mouth", "smile"), "blink": 0.0,
            "arm_l": 0.0, "arm_r": 0.0, "color": None, "emote": None, "emote_s": 0.0,
        }

    def apply(self, st):
        r = self.root
        r.location = st["pos"]
        r.rotation_euler = [math.radians(a) for a in st["rot"]]
        s = st["scale"] * st["vis"]
        r.scale = (max(s, 1e-4),) * 3
        self.squash.scale = st["sq"]

    def keys(self, frame):
        self.root.keyframe_insert("location", frame=frame)
        self.root.keyframe_insert("rotation_euler", frame=frame)
        self.root.keyframe_insert("scale", frame=frame)
        self.squash.keyframe_insert("scale", frame=frame)


class Character(Actor):
    MOUTHS = ("smile", "open", "o", "flat", "sad", "grin")

    def build(self, font):
        sp = self.spec
        color = sp.get("color", "#FFB703")
        kind = sp.get("material", "clay")
        self.root = empty(self.id)
        self.squash = empty(self.id + "_squash", self.root)
        body_mat = make_material(self.id + "_body", color, kind)
        self.body_mat = body_mat
        shape = sp.get("body", "bean")  # bean | round | tall | cube
        if shape == "round":
            rx, ry, rz = 0.62, 0.58, 0.62
        elif shape == "tall":
            rx, ry, rz = 0.45, 0.42, 0.9
        else:
            rx, ry, rz = 0.55, 0.5, 0.72
        cz = rz
        self.height = 2 * rz
        if shape == "cube":
            body = prim("cube", self.id + "_body", self.squash, (0, 0, 0.62), (0.58, 0.5, 0.62))
            bevel(body, 0.18, 6)
            rx, ry, rz, cz = 0.58, 0.5, 0.62, 0.62
            self.height = 1.24
        else:
            body = prim("sphere", self.id + "_body", self.squash, (0, 0, cz), (rx, ry, rz))
            smooth(body, 1)
        set_mat(body, body_mat)

        def front_y(x, z):
            if shape == "cube":
                return -ry
            v = 1 - (x / rx) ** 2 - ((z - cz) / rz) ** 2
            return -ry * math.sqrt(max(v, 0.0))

        # Ojos
        eye_big = {"big": 1.25, "normal": 1.0, "small": 0.75}.get(sp.get("eyes", "normal"), 1.0)
        er = 0.12 * eye_big
        ez = cz + rz * 0.28
        ex = rx * 0.36
        white = make_material("eye_white", "#FFFFFF", "glossy")
        black = make_material("eye_black", "#111111", "glossy")
        self.eyes, self.pupils = [], []
        for side in (-1, 1):
            x = side * ex
            y = front_y(x, ez) + er * 0.45
            eg = empty(f"{self.id}_eye{side}", self.squash, (x, y, ez))
            w = prim("sphere", f"{self.id}_eyew{side}", eg, (0, 0, 0), (er, er * 0.6, er * 1.15))
            smooth(w, 0)
            set_mat(w, white)
            pp = empty(f"{self.id}_pup{side}", eg, (0, -er * 0.5, 0))
            p = prim("sphere", f"{self.id}_pupil{side}", pp, (0, 0, 0), (er * 0.55, er * 0.3, er * 0.62))
            smooth(p, 0)
            set_mat(p, black)
            hl = prim("sphere", f"{self.id}_hl{side}", pp, (er * 0.2, -er * 0.22, er * 0.25),
                      (er * 0.16, er * 0.08, er * 0.16))
            set_mat(hl, make_material("hl", "#FFFFFF", "emission", 2.0))
            self.eyes.append(eg)
            self.pupils.append(pp)
            self.er = er
        # Cejas (opcionales, útiles para enojo/sorpresa)
        self.brows = []
        if sp.get("brows", True):
            for side in (-1, 1):
                x = side * ex
                b = prim("cube", f"{self.id}_brow{side}", self.squash,
                         (x, front_y(x, ez + er * 1.6) - 0.01, ez + er * 1.6), (er * 0.8, 0.02, 0.022))
                bevel(b, 0.015, 3)
                set_mat(b, black)
                self.brows.append((b, side))

        # Boca: un objeto por forma; se muestra/oculta por escala
        mz = cz + rz * 0.02
        my = front_y(0, mz) + 0.005
        mouth_mat = make_material("mouth", "#3A1020", "clay")
        self.mouths = {}
        self.mouths["smile"] = arc_curve(self.id + "_m_smile", self.squash, 0.22, 0.07, 0.022, (0, my, mz))
        self.mouths["sad"] = arc_curve(self.id + "_m_sad", self.squash, 0.2, -0.06, 0.022, (0, my, mz - 0.04))
        self.mouths["flat"] = arc_curve(self.id + "_m_flat", self.squash, 0.16, 0.0, 0.02, (0, my, mz))
        self.mouths["open"] = prim("sphere", self.id + "_m_open", self.squash, (0, my + 0.03, mz - 0.03),
                                   (0.11, 0.05, 0.09))
        self.mouths["o"] = prim("sphere", self.id + "_m_o", self.squash, (0, my + 0.03, mz - 0.02),
                                (0.05, 0.04, 0.06))
        g = prim("sphere", self.id + "_m_grin", self.squash, (0, my + 0.03, mz - 0.02), (0.15, 0.04, 0.07))
        self.mouths["grin"] = g
        for k, o in self.mouths.items():
            if o.type == "MESH":
                smooth(o, 0)
            if o.type == "MESH":
                set_mat(o, mouth_mat)
            else:
                o.data.materials.append(mouth_mat)
        # Mejillas
        if sp.get("cheeks", True):
            blush = make_material("blush", sp.get("cheek_color", "#FF7FA0"), "clay")
            for side in (-1, 1):
                x = side * rx * 0.62
                z = cz - rz * 0.02
                c = prim("sphere", f"{self.id}_cheek{side}", self.squash, (x, front_y(x, z) + 0.02, z),
                         (0.07, 0.02, 0.045))
                set_mat(c, blush)
        # Brazos (con pivote en el hombro)
        self.arms = {}
        if sp.get("arms", True):
            for side, nm in ((-1, "arm_r"), (1, "arm_l")):  # derecha del personaje = izquierda en pantalla
                piv = empty(f"{self.id}_{nm}", self.squash, (side * rx * 0.95, 0, cz - rz * 0.05))
                a = prim("sphere", f"{self.id}_{nm}_m", piv, (side * 0.06, 0, -0.2), (0.085, 0.085, 0.24))
                smooth(a, 0)
                set_mat(a, body_mat)
                piv.rotation_euler = (0, side * math.radians(-18), 0)
                self.arms[nm] = (piv, side)
        # Pies
        if sp.get("feet", True):
            fm = make_material(self.id + "_feet", sp.get("feet_color", color), kind)
            for side in (-1, 1):
                f = prim("sphere", f"{self.id}_foot{side}", self.squash, (side * rx * 0.42, -0.06, 0.06),
                         (0.16, 0.2, 0.08))
                smooth(f, 0)
                set_mat(f, fm)
        # Sombreros / accesorios
        hat = sp.get("hat", "none")
        top = 2 * rz if shape != "cube" else 1.24
        hat_color = sp.get("hat_color", "#E63946")
        if hat == "party":
            h = prim("cone", self.id + "_hat", self.squash, (0.05, 0, top + 0.22), (0.2, 0.2, 0.3),
                     (0, math.radians(-12), 0))
            set_mat(h, make_material("hat", hat_color, "glossy"))
            smooth(h, 0)
            pom = prim("sphere", self.id + "_pom", self.squash, (0.12, 0, top + 0.53), (0.07,) * 3)
            set_mat(pom, make_material("pom", "#FFFFFF", "clay"))
        elif hat == "top":
            h = prim("cylinder", self.id + "_hat", self.squash, (0, 0, top + 0.18), (0.24, 0.24, 0.2))
            b = prim("cylinder", self.id + "_brim", self.squash, (0, 0, top - 0.0), (0.38, 0.38, 0.02))
            m = make_material("tophat", "#1D1D1D", "plastic")
            set_mat(h, m)
            set_mat(b, m)
        elif hat == "crown":
            h = prim("cylinder", self.id + "_hat", self.squash, (0, 0, top + 0.06), (0.24, 0.24, 0.12))
            set_mat(h, make_material("gold", "#FFC53D", "metal"))
        elif hat == "cap":
            h = prim("sphere", self.id + "_hat", self.squash, (0, 0, top - 0.1), (rx * 0.8, ry * 0.84, 0.22))
            smooth(h, 1)
            vz = top - 0.2
            v = prim("cylinder", self.id + "_visor", self.squash, (0, front_y(0, vz) - 0.12, vz), (0.24, 0.2, 0.018),
                     (math.radians(-6), 0, 0))
            bevel(v, 0.01, 2)
            m = make_material("cap", hat_color, "plastic")
            set_mat(h, m)
            set_mat(v, m)
        elif hat == "antenna":
            st = prim("cylinder", self.id + "_ant", self.squash, (0, 0, top + 0.15), (0.015, 0.015, 0.18))
            set_mat(st, make_material("ant", "#333333", "plastic"))
            b = prim("sphere", self.id + "_antb", self.squash, (0, 0, top + 0.36), (0.07,) * 3)
            set_mat(b, make_material("antb", hat_color, "emission", 4))
        # Emote flotante (texto 3D sobre la cabeza): se crea por demanda
        self.top = top
        self.font = font
        self.emote_objs = {}
        self.mats = [body_mat]

    def emote_obj(self, symbol, color):
        if symbol not in self.emote_objs:
            fnt = self.font if all(c.isascii() for c in symbol) else SYMBOL_FONT
            o = text_obj(f"{self.id}_emote_{len(self.emote_objs)}", symbol, None, size=0.55, font_path=fnt)
            set_mat(o, make_material("emote_" + color, color, "glossy"))
            o.parent = self.root
            o.location = (0.45, 0, self.top + 0.35)
            o.scale = (0.0001,) * 3
            self.emote_objs[symbol] = o
        return self.emote_objs[symbol]

    def apply(self, st):
        super().apply(st)
        lx, lz = st["look"]
        for p in self.pupils:
            p.location = (lx * self.er * 0.45, -self.er * 0.5, lz * self.er * 0.45)
        b = clamp01(st["blink"])
        for e in self.eyes:
            e.scale = (1, 1, max(1 - b * 0.92, 0.05))
        base = {"open": (0.11, 0.05, 0.09), "o": (0.05, 0.04, 0.06), "grin": (0.15, 0.04, 0.07)}
        for nm, o in self.mouths.items():
            on = nm == st["mouth"]
            if o.type == "MESH":
                o.scale = base[nm] if on else (1e-4,) * 3
            else:
                o.scale = (1, 1, 1) if on else (1e-4,) * 3
        for nm, (piv, side) in self.arms.items():
            piv.rotation_euler = (0, side * math.radians(-18 - st[nm]), 0)
        for b_obj, side in self.brows:
            b_obj.rotation_euler = (0, side * math.radians(st.get("brow", 0)), 0)
        for sym, o in self.emote_objs.items():
            s = st["emote_s"] if st["emote"] == sym else 0.0
            o.scale = (max(s, 1e-4),) * 3

    def keys(self, frame):
        super().keys(frame)
        for p in self.pupils:
            p.keyframe_insert("location", frame=frame)
        for e in self.eyes:
            e.keyframe_insert("scale", frame=frame)
        for o in self.mouths.values():
            o.keyframe_insert("scale", frame=frame)
        for piv, _ in self.arms.values():
            piv.keyframe_insert("rotation_euler", frame=frame)
        for b_obj, _ in self.brows:
            b_obj.keyframe_insert("rotation_euler", frame=frame)
        for o in self.emote_objs.values():
            o.keyframe_insert("scale", frame=frame)


class Prop(Actor):
    def build(self, font):
        sp = self.spec
        self.root = empty(self.id)
        self.squash = empty(self.id + "_squash", self.root)
        color = sp.get("color", "#8ECAE6")
        kind = sp.get("material", "plastic")
        mat = make_material(self.id + "_mat", color, kind, sp.get("emission", 0.0))
        self.mats = [mat]
        size = sp.get("size", 1.0)
        if isinstance(size, (int, float)):
            size = [size, size, size]
        sx, sy, sz = size
        shape = sp.get("shape", "cube")
        P = self.squash
        objs = []
        if shape == "cube":
            o = prim("cube", self.id + "_m", P, (0, 0, sz / 2), (sx / 2, sy / 2, sz / 2))
            bevel(o, min(size) * 0.08, 4)
            objs.append(o)
        elif shape in ("sphere", "ball"):
            o = prim("sphere", self.id + "_m", P, (0, 0, sz / 2), (sx / 2, sy / 2, sz / 2))
            smooth(o, 1)
            objs.append(o)
        elif shape == "cylinder":
            o = prim("cylinder", self.id + "_m", P, (0, 0, sz / 2), (sx / 2, sy / 2, sz / 2))
            bevel(o, min(size) * 0.06, 4)
            objs.append(o)
        elif shape == "cone":
            o = prim("cone", self.id + "_m", P, (0, 0, sz / 2), (sx / 2, sy / 2, sz / 2))
            smooth(o, 0)
            objs.append(o)
        elif shape in ("torus", "donut", "ring"):
            o = prim("torus", self.id + "_m", P, (0, 0, sz * 0.18), (sx / 2.7, sy / 2.7, sx / 2.7),
                     minor=0.35)
            smooth(o, 1)
            objs.append(o)
            if shape == "donut":
                ic = prim("torus", self.id + "_icing", P, (0, 0, sz * 0.18 + sx * 0.04),
                          (sx / 2.7, sy / 2.7, sx / 3.6), minor=0.36)
                smooth(ic, 1)
                set_mat(ic, make_material("icing", sp.get("icing", "#FF8FB1"), "glossy"))
        elif shape == "capsule":
            o = prim("sphere", self.id + "_m", P, (0, 0, sz / 2), (sx / 2, sy / 2, sz / 2))
            smooth(o, 1)
            objs.append(o)
        elif shape == "coin":
            o = prim("cylinder", self.id + "_m", P, (0, 0, sz / 2), (sx / 2, sx * 0.06, sx / 2),
                     (math.radians(90), 0, 0))
            bevel(o, sx * 0.03, 3)
            objs.append(o)
            mat = make_material(self.id + "_mat", color if "color" in sp else "#FFC53D", "metal")
            self.mats = [mat]
        elif shape == "gift":
            o = prim("cube", self.id + "_m", P, (0, 0, sz / 2), (sx / 2, sy / 2, sz / 2))
            bevel(o, min(size) * 0.05, 3)
            objs.append(o)
            rib = make_material("ribbon", sp.get("ribbon", "#FFD166"), "glossy")
            for r in ((sx * 0.08, sy / 2 + 0.01, sz / 2 + 0.01), (sx / 2 + 0.01, sy * 0.08, sz / 2 + 0.01)):
                b = prim("cube", self.id + "_rib", P, (0, 0, sz / 2), r)
                set_mat(b, rib)
            bow = prim("torus", self.id + "_bow", P, (0, 0, sz + 0.05), (0.12, 0.05, 0.12), minor=0.4)
            set_mat(bow, rib)
        elif shape == "button":  # botón rojo gigante
            base = prim("cylinder", self.id + "_base", P, (0, 0, sz * 0.15), (sx / 2, sx / 2, sz * 0.15))
            bevel(base, 0.03, 3)
            set_mat(base, make_material("btnbase", "#DDDDDD", "plastic"))
            o = prim("cylinder", self.id + "_m", P, (0, 0, sz * 0.4), (sx * 0.36, sx * 0.36, sz * 0.14))
            bevel(o, 0.06, 5)
            objs.append(o)
        elif shape == "star":
            o = text_obj(self.id + "_m", "★", P, size=sx * 1.3, extrude=sy * 0.2, font_path=SYMBOL_FONT)
            o.location = (0, 0, sz / 2)
            objs.append(o)
        elif shape == "heart":
            o = text_obj(self.id + "_m", "♥", P, size=sx * 1.4, extrude=sy * 0.2, font_path=SYMBOL_FONT)
            o.location = (0, 0, sz / 2)
            objs.append(o)
        elif shape == "text":
            o = text_obj(self.id + "_m", sp.get("text", "?"), P, size=sx, extrude=sy * 0.15, font_path=font)
            o.location = (0, 0, sz / 2)
            objs.append(o)
        else:
            raise ValueError(f"Forma desconocida: {shape}")
        for o in objs:
            if o.type == "MESH":
                set_mat(o, self.mats[0])
            else:
                o.data.materials.append(self.mats[0])
        self.height = sz


class ArrayActor(Actor):
    """Cuadrícula de piezas animadas en ola: ideal para loops hipnóticos."""

    def build(self, font):
        sp = self.spec
        self.root = empty(self.id)
        self.squash = empty(self.id + "_squash", self.root)
        nx, ny = sp.get("count", [5, 5])
        spc = sp.get("spacing", 0.6)
        size = sp.get("piece_size", spc * 0.8)
        colors = sp.get("colors", ["#FF6B6B", "#FFD93D", "#6BCB77", "#4D96FF"])
        shape = sp.get("shape", "cube")
        self.pieces = []
        for i in range(nx):
            for j in range(ny):
                x = (i - (nx - 1) / 2) * spc
                y = (j - (ny - 1) / 2) * spc
                c = colors[(i + j) % len(colors)]
                piv = empty(f"{self.id}_p{i}_{j}", self.squash, (x, y, 0))
                if shape == "sphere":
                    o = prim("sphere", f"{self.id}_m{i}_{j}", piv, (0, 0, size / 2), (size / 2,) * 3)
                    smooth(o, 0)
                elif shape == "cylinder":
                    o = prim("cylinder", f"{self.id}_m{i}_{j}", piv, (0, 0, size / 2), (size / 2, size / 2, size / 2))
                    bevel(o, size * 0.08, 3)
                else:
                    o = prim("cube", f"{self.id}_m{i}_{j}", piv, (0, 0, size / 2), (size / 2,) * 3)
                    bevel(o, size * 0.12, 3)
                set_mat(o, make_material(f"arr_{c}", c, sp.get("material", "plastic")))
                self.pieces.append((piv, x, y))
        self.wave = sp.get("wave", {"mode": "height", "amp": 0.4, "period": 2.0, "pattern": "radial"})

    def apply(self, st):
        super().apply(st)
        t = st["_t"]
        w = self.wave
        amp, per = w.get("amp", 0.4), w.get("period", 2.0)
        for piv, x, y in self.pieces:
            pat = w.get("pattern", "radial")
            d = math.hypot(x, y) if pat == "radial" else (x if pat == "x" else (x + y if pat == "diag" else y))
            ph = 2 * math.pi * (t / per - d * w.get("freq", 0.35))
            v = (math.sin(ph) + 1) / 2
            mode = w.get("mode", "height")
            if mode == "height":
                piv.location.z = 0
                piv.scale = (1, 1, 1 + v * amp * 3)
            elif mode == "bounce":
                piv.location.z = v * amp
                piv.scale = (1, 1, 1)
            elif mode == "rotate":
                piv.rotation_euler = (0, 0, ph)
            elif mode == "scale":
                s = 0.3 + 0.7 * v
                piv.scale = (s, s, s)

    def keys(self, frame):
        super().keys(frame)
        for piv, _, _ in self.pieces:
            piv.keyframe_insert("location", frame=frame)
            piv.keyframe_insert("scale", frame=frame)
            piv.keyframe_insert("rotation_euler", frame=frame)


# --------------------------------------------------------------------------- modelos compuestos


def superbody_mesh(name, L, W, H, e1=0.45, e2=0.45, nose=0.7, tail=0.9, taper=0.8, cut=None, seg=64, ring=32):
    """Carrocería tipo auto: superelipsoide alargado en X (frente en +X), con capó más bajo
    (nose), cola (tail) y ancho afinado en los extremos (taper). `cut` = [xmin, xmax] deja solo
    ese tramo (cerrando los cortes) para armar el auto por paneles que encajan perfecto."""
    import bmesh

    def sgnpow(v, e):
        return math.copysign(abs(v) ** e, v)

    bm = bmesh.new()
    rows = []
    for i in range(ring + 1):
        th = -math.pi / 2 + math.pi * i / ring
        row = []
        for j in range(seg):
            ph = -math.pi + 2 * math.pi * j / seg
            x = L / 2 * sgnpow(math.cos(th), e1) * sgnpow(math.cos(ph), e2)
            y = W / 2 * sgnpow(math.cos(th), e1) * sgnpow(math.sin(ph), e2)
            z = H / 2 * sgnpow(math.sin(th), e1)
            u = x / (L / 2)  # -1 cola … +1 nariz
            hz = 1 + (nose - 1) * max(u, 0) ** 1.5 + (tail - 1) * max(-u, 0) ** 1.5
            wy = 1 + (taper - 1) * abs(u) ** 2.5
            if z > 0:
                z *= hz
            else:
                z *= 0.55  # piso más plano
            row.append(bm.verts.new((x, y * wy, z)))
        rows.append(row)
    for i in range(ring):
        for j in range(seg):
            a, b = rows[i][j], rows[i][(j + 1) % seg]
            c, d = rows[i + 1][(j + 1) % seg], rows[i + 1][j]
            if len({a, b, c, d}) == 4:
                try:
                    bm.faces.new((a, b, c, d))
                except ValueError:
                    pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if cut:
        from mathutils import Vector
        xmin, xmax = cut
        if xmin is not None and xmin > -L:
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
            r = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector((xmin, 0, 0)), plane_no=Vector((1, 0, 0)),
                                       clear_inner=True)
            edges = [e for e in r["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
            if edges:
                bmesh.ops.holes_fill(bm, edges=edges)
        if xmax is not None and xmax < L:
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
            r = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector((xmax, 0, 0)), plane_no=Vector((1, 0, 0)),
                                       clear_outer=True)
            edges = [e for e in r["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
            if edges:
                bmesh.ops.holes_fill(bm, edges=edges)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = True
    o = bpy.data.objects.new(name, me)
    link(o)
    return o


def build_part(name, part, parent, default_mat, font):
    """Crea una sub-pieza de un modelo compuesto. Devuelve (objeto, usa_material_del_actor)."""
    kind = part.get("prim", "box")
    size = part.get("size", [0.2, 0.2, 0.2])
    if isinstance(size, (int, float)):
        size = [size] * 3
    sx, sy, sz = size
    pos = part.get("pos", [0, 0, 0])
    rot = [math.radians(a) for a in part.get("rot", [0, 0, 0])]
    if kind == "box":
        o = prim("cube", name, parent, pos, (sx / 2, sy / 2, sz / 2), rot)
        if part.get("bevel", min(size) * 0.15):
            bevel(o, part.get("bevel", min(size) * 0.15), 3)
    elif kind in ("sphere", "capsule"):
        o = prim("sphere", name, parent, pos, (sx / 2, sy / 2, sz / 2), rot)
        smooth(o, part.get("subdiv", 0))
    elif kind == "cylinder":
        o = prim("cylinder", name, parent, pos, (sx / 2, sy / 2, sz / 2), rot)
        if part.get("bevel", 0.0):
            bevel(o, part["bevel"], 3)
        else:
            for pl in o.data.polygons:
                pl.use_smooth = len(pl.vertices) == 4
    elif kind == "cone":
        o = prim("cone", name, parent, pos, (sx / 2, sy / 2, sz / 2), rot, r2=part.get("top", 0))
        smooth(o, 0)
    elif kind == "torus":
        bpy.ops.mesh.primitive_torus_add(major_radius=part.get("radius", 0.3), minor_radius=part.get("tube", 0.1),
                                         major_segments=48, minor_segments=16)
        o = active_obj()
        o.name = name
        o.parent = parent
        o.location = pos
        o.rotation_euler = rot
        smooth(o, 0)
    elif kind == "superbody":
        o = superbody_mesh(name, sx, sy, sz, *part.get("exp", [0.45, 0.45]), nose=part.get("nose", 0.7),
                           tail=part.get("tail", 0.9), taper=part.get("taper", 0.8), cut=part.get("cut"),
                           seg=part.get("seg", 64), ring=part.get("ring", 32))
        o.parent = parent
        o.location = pos
        o.rotation_euler = rot
        if part.get("subdiv", 1):
            mod = o.modifiers.new("subd", "SUBSURF")
            mod.levels = mod.render_levels = part.get("subdiv", 1)
    elif kind == "text":
        o = text_obj(name, part.get("text", "?"), parent, size=sx, extrude=sy * 0.15, font_path=font)
        o.location = pos
        o.rotation_euler = [math.radians(90) + rot[0], rot[1], rot[2]]
    else:
        raise ValueError(f"prim desconocido: {kind}")
    if "color" in part:
        m = make_material(f"{name}_m", part["color"], part.get("material", "plastic"), part.get("emission", 0.0))
        own = False
    else:
        m = default_mat
        own = True
    if o.type == "MESH":
        set_mat(o, m)
    else:
        o.data.materials.append(m)
    return o, own


class Model(Actor):
    """Actor compuesto por piezas primitivas ("parts"): sirve para autos, máquinas, muebles…
    Las piezas sin "color" usan el color del actor (y cambian con la acción `color`)."""

    def build(self, font):
        sp = self.spec
        self.root = empty(self.id)
        self.squash = empty(self.id + "_squash", self.root)
        mat = make_material(self.id + "_mat", sp.get("color", "#D62828"), sp.get("material", "glossy"))
        self.mats = [mat]
        wire = sp.get("wireframe")  # modo "plano de diseño": solo aristas luminosas
        if wire:
            mat = make_material(self.id + "_wire", sp.get("color", "#7FDBFF"), "emission", sp.get("emission", 4.0))
            self.mats = [mat]
        for i, part in enumerate(sp.get("parts", [])):
            if wire:
                part = {k: v for k, v in part.items() if k not in ("color", "material", "emission")}
            o, _ = build_part(f"{self.id}_{i}", part, self.squash, mat, font)
            if wire and o.type == "MESH":
                w = o.modifiers.new("wire", "WIREFRAME")
                w.thickness = float(wire) if not isinstance(wire, bool) else 0.012
                w.use_replace = True
            if "cutout" in part and o.type == "MESH":  # hueco (p. ej. cabina) por booleano
                c = part["cutout"]
                cut = prim("cube", f"{self.id}_{i}_cut", self.squash, c["pos"], [v / 2 for v in c["size"]])
                cut.hide_render = True
                cut.display_type = "WIRE"
                b = o.modifiers.new("cut", "BOOLEAN")
                b.operation = "DIFFERENCE"
                b.object = cut
        self.height = sp.get("height", 1.0)


class Group(Actor):
    """Pivote vacío: otros actores con "parent": "<id>" se mueven/giran con él (p. ej. tornamesa)."""

    def build(self, font):
        self.root = empty(self.id)
        self.squash = empty(self.id + "_squash", self.root)


# --------------------------------------------------------------------------- confeti


class Burst:
    def __init__(self, spec, idx, fps):
        self.t0 = spec["t"]
        self.at = spec.get("at", [0, 0, 1])
        self.n = spec.get("count", 40)
        self.colors = spec.get("colors", ["#FF595E", "#FFCA3A", "#8AC926", "#1982C4", "#6A4C93"])
        self.power = spec.get("power", 4.0)
        self.life = spec.get("life", 1.6)
        rnd = random.Random(idx * 101 + 7)
        self.parts = []
        for i in range(self.n):
            c = self.colors[i % len(self.colors)]
            o = prim("cube", f"burst{idx}_{i}", None, self.at, (0.05, 0.05, 0.012))
            set_mat(o, make_material("conf_" + c, c, "plastic"))
            ang = rnd.uniform(0, 2 * math.pi)
            el = rnd.uniform(0.3, 1.2)
            sp = self.power * rnd.uniform(0.5, 1.0)
            v = (math.cos(ang) * math.cos(el) * sp, math.sin(ang) * math.cos(el) * sp * 0.5, math.sin(el) * sp)
            w = (rnd.uniform(-15, 15), rnd.uniform(-15, 15), rnd.uniform(-15, 15))
            self.parts.append((o, v, w))

    def apply(self, t, frame):
        dt = t - self.t0
        for o, v, w in self.parts:
            if dt < 0 or dt > self.life:
                o.scale = (1e-4,) * 3
            else:
                k = 1 - max(0, (dt - self.life * 0.7) / (self.life * 0.3))
                o.scale = (0.05 * k, 0.05 * k, 0.012 * k)
                z = self.at[2] + v[2] * dt - 4.9 * dt * dt
                drag = 1 / (1 + dt * 0.8)
                o.location = (self.at[0] + v[0] * dt * drag, self.at[1] + v[1] * dt * drag, max(z, 0.02))
                o.rotation_euler = (w[0] * dt, w[1] * dt, w[2] * dt)
            o.keyframe_insert("location", frame=frame)
            o.keyframe_insert("scale", frame=frame)
            o.keyframe_insert("rotation_euler", frame=frame)


# --------------------------------------------------------------------------- acciones


def act_end(a):
    return a["t"] + a.get("dur", 0.0)


def apply_action(a, st, t, actor, cues, collect):
    """Modifica el estado `st` del actor en el tiempo t según la acción `a`.
    Si collect=True además agrega efectos de sonido automáticos a `cues`."""
    do = a["do"]
    t0 = a["t"]
    dur = max(a.get("dur", DEFAULTS.get(do, 0.5)), 1e-3)
    p = clamp01((t - t0) / dur)
    e = a.get("ease")
    sfx = a.get("sfx", "auto")

    def cue(name, when, vol=0.8):
        if collect and sfx is not None and sfx is not False:
            cues.append({"t": round(when, 3), "name": sfx if (isinstance(sfx, str) and sfx != "auto") else name,
                         "vol": a.get("vol", vol)})

    if do == "move":
        st["pos"] = vlerp(st["pos"], a["to"], ease(e or "inout", p))
        if collect and a.get("sfx") not in (None, "auto"):
            cue("whoosh", t0)
    elif do in ("hop", "jump"):
        h = a.get("height", 0.8)
        n = a.get("times", 1)
        seg = 1.0 / n
        k = min(int(p / seg), n - 1) if p < 1 else n - 1
        lp = (p - k * seg) / seg if p < 1 else 1.0
        if do == "hop" and "to" in a:
            st["pos"] = vlerp(st["pos"], a["to"], ease("inout", p))
        st["pos"][2] += h * 4 * lp * (1 - lp) if p < 1 else 0
        # stretch en el aire, squash al aterrizar
        if 0 < lp < 1 and p < 1:
            s = 1 + 0.18 * math.sin(lp * math.pi)
            st["sq"] = [st["sq"][0] / math.sqrt(s), st["sq"][1] / math.sqrt(s), st["sq"][2] * s]
        land = t - (t0 + (k + (1 if p >= 1 else 0)) * seg * dur) if p >= 1 else None
        if p >= 1:
            dt = t - (t0 + dur)
            if dt < 0.3:
                s = 1 - 0.25 * math.exp(-dt * 12) * math.cos(dt * 30)
                st["sq"] = [st["sq"][0] / math.sqrt(s), st["sq"][1] / math.sqrt(s), st["sq"][2] * s]
        for i in range(n):
            cue("boing" if do == "jump" else "hop", t0 + i * seg * dur, 0.6)
        cue("thud", t0 + dur, 0.6)
    elif do == "fall":
        h = a.get("from_height", 4.0)
        if t < t0:
            st["vis"] = 0.0 if a.get("appear", True) else st["vis"]
        else:
            st["vis"] = 1.0 if a.get("appear", True) else st["vis"]
            st["pos"][2] += h * (1 - ease("bounce", p))
            if p >= 1:
                dt = t - (t0 + dur)
                if dt < 0.35:
                    s = 1 - 0.3 * math.exp(-dt * 10) * math.cos(dt * 28)
                    st["sq"] = [st["sq"][0] / math.sqrt(s), st["sq"][1] / math.sqrt(s), st["sq"][2] * s]
        for frac, vol in ((1 / 2.75, 0.9), (2 / 2.75, 0.45), (2.5 / 2.75, 0.25)):
            cue("bonk", t0 + dur * frac, vol)
        cue("whistle_down", t0, 0.35)
    elif do == "spin":
        axis = {"x": 0, "y": 1, "z": 2}[a.get("axis", "z")]
        st["rot"][axis] += a.get("angle", 360) * ease(e or "inout", p)
        cue("whoosh", t0, 0.5)
    elif do == "turn":
        st["rot"][2] = lerp(st["rot"][2], a.get("angle", 0), ease(e or "back", p))
    elif do == "tilt":
        axis = {"x": 0, "y": 1, "z": 2}[a.get("axis", "y")]
        st["rot"][axis] = lerp(st["rot"][axis], a.get("angle", 15), ease(e or "back", p))
        if abs(a.get("angle", 0)) >= 80:
            cue("thud", t0 + dur, 0.7)
    elif do == "squash":
        amt = a.get("amount", 0.3)
        s = 1 - amt * math.sin(p * math.pi) * (1 if p < 1 else 0)
        st["sq"] = [st["sq"][0] / math.sqrt(s), st["sq"][1] / math.sqrt(s), st["sq"][2] * s]
        cue("squeak", t0, 0.5)
    elif do == "wobble":
        amt = a.get("amount", 0.15)
        s = 1 + amt * math.sin(p * math.pi * 8) * (1 - p) if p < 1 else 1
        st["sq"] = [st["sq"][0] / math.sqrt(s), st["sq"][1] / math.sqrt(s), st["sq"][2] * s]
        cue("boing", t0, 0.45)
    elif do == "pop_in":
        st["vis"] = ease("back", p) if t >= t0 else 0.0
        cue("pop", t0, 0.7)
    elif do == "fly_in":  # llega desde un desplazamiento y encaja en su lugar ("clac")
        if t < t0:
            st["vis"] = 0.0
        else:
            st["vis"] = 1.0
            off = a.get("from", [0, 0, 2.5])
            k = 1 - ease(e or "out", p)
            st["pos"] = [st["pos"][i] + off[i] * k for i in range(3)]
            if "spin" in a:
                st["rot"][2] += a["spin"] * k
            if p >= 1:
                dt = t - (t0 + dur)
                if dt < 0.25:
                    s = 1 - 0.12 * math.exp(-dt * 14) * math.cos(dt * 34)
                    st["sq"] = [st["sq"][0] / math.sqrt(s), st["sq"][1] / math.sqrt(s), st["sq"][2] * s]
        cue("whoosh", t0, 0.35)
        cue(a.get("land_sfx", "clunk"), t0 + dur, 0.75)
    elif do == "pop_out":
        if t >= t0:
            st["vis"] *= 1 - ease("in_back", p)
        cue("pop", t0, 0.6)
    elif do == "show":
        st["vis"] = 1.0 if t >= t0 else st["vis"]
    elif do == "hide":
        st["vis"] = 0.0 if t >= t0 else st["vis"]
    elif do == "grow":
        st["scale"] = lerp(st["scale"], a.get("to", 1.5), ease(e or "back", p))
        cue("slide_up" if a.get("to", 1.5) > st["scale"] else "slide_down", t0, 0.5)
    elif do == "shake":
        if p < 1 and t >= t0:
            amp = a.get("amp", 0.08) * (1 - p if a.get("decay", True) else 1)
            st["pos"][0] += amp * noise1(1, t * 3)
            st["pos"][1] += amp * 0.3 * noise1(2, t * 3)
        cue("rumble", t0, 0.5)
    elif do == "dance":
        if t0 <= t < t0 + dur:
            bpm = a.get("bpm", 120)
            beat = (t - t0) * bpm / 60
            st["pos"][2] += abs(math.sin(beat * math.pi)) * a.get("height", 0.15)
            st["rot"][1] += math.sin(beat * math.pi) * 12
            st["rot"][2] += math.sin(beat * math.pi / 2) * 20
            s = 1 + 0.06 * math.cos(beat * 2 * math.pi)
            st["sq"] = [st["sq"][0] / math.sqrt(s), st["sq"][1] / math.sqrt(s), st["sq"][2] * s]
            st["arm_l"] = 60 + 50 * math.sin(beat * math.pi)
            st["arm_r"] = 60 - 50 * math.sin(beat * math.pi)
    elif do == "color":
        st["color"] = (a["to"], ease(e or "inout", p), st.get("_base_color"))
        cue("sparkle", t0, 0.4)
    # --- solo personajes
    elif do == "look":
        st["look"] = vlerp(st["look"], [a.get("x", 0), a.get("y", 0)], ease("out", min(1, p * 2)))
    elif do == "mouth":
        if t >= t0:
            st["mouth"] = a.get("shape", "smile")
    elif do == "talk":
        if t0 <= t < t0 + dur:
            ph = int((t - t0) * a.get("rate", 9))
            st["mouth"] = "open" if ph % 2 == 0 else a.get("rest", "o")
        n = int(dur * a.get("rate", 9) / 2)
        for i in range(n):
            cue("blip", t0 + i * 2 / a.get("rate", 9), 0.35)
    elif do == "blink":
        hold = a.get("hold", 0)
        if t0 <= t <= t0 + 0.12 + hold:
            if t <= t0 + 0.06:
                st["blink"] = (t - t0) / 0.06
            elif t <= t0 + 0.06 + hold:
                st["blink"] = 1
            else:
                st["blink"] = 1 - (t - t0 - 0.06 - hold) / 0.06
    elif do == "eyes_closed":
        st["blink"] = ease("out", p) if a.get("closed", True) else 1 - ease("out", p)
    elif do == "brow":
        st["brow"] = lerp(st.get("brow", 0), a.get("angle", 20), ease("out", p))
    elif do == "wave":
        if t0 <= t < t0 + dur:
            arm = a.get("arm", "arm_r")
            k = min(1, (t - t0) / 0.2, (t0 + dur - t) / 0.2)
            st[arm] = k * (140 + 25 * math.sin((t - t0) * 14))
    elif do == "arms_up":
        v = a.get("angle", 150) * ease("back", p)
        st["arm_l"] = max(st["arm_l"], v)
        st["arm_r"] = max(st["arm_r"], v)
    elif do == "arms_down":
        st["arm_l"] = lerp(st["arm_l"], 0, ease("out", p))
        st["arm_r"] = lerp(st["arm_r"], 0, ease("out", p))
    elif do == "emote":
        if t0 <= t < t0 + dur:
            st["emote"] = a.get("symbol", "!")
            k = min(ease("back", (t - t0) / 0.25), ease("out", (t0 + dur - t) / 0.2))
            st["emote_s"] = clamp01(k) * (1 + 0.06 * math.sin((t - t0) * 12))
        cue({"!": "ding", "?": "huh", "♥": "sparkle", "!!": "ding"}.get(a.get("symbol", "!"), "pop"), t0, 0.6)
    elif do == "sfx":
        cue(a.get("name", "pop"), t0, a.get("vol", 0.8))
    else:
        raise ValueError(f"Acción desconocida '{do}'")


DEFAULTS = {"fly_in": 0.7, "move": 0.6, "hop": 0.6, "jump": 0.55, "fall": 0.9, "spin": 0.6, "turn": 0.4, "tilt": 0.4,
            "squash": 0.35, "wobble": 0.8, "pop_in": 0.35, "pop_out": 0.3, "grow": 0.5, "shake": 0.6,
            "dance": 2.0, "color": 0.5, "look": 0.25, "talk": 1.0, "wave": 1.2, "arms_up": 0.3,
            "arms_down": 0.3, "emote": 1.2, "brow": 0.2, "eyes_closed": 0.15}


# --------------------------------------------------------------------------- cámara


class Cam:
    def __init__(self, spec):
        c = spec.get("camera", {})
        self.pos = c.get("pos", [0, -8, 2.2])
        self.target = c.get("target", [0, 0, 0.8])
        self.lens = c.get("lens", 50)
        cd = bpy.data.cameras.new("Camera")
        cd.lens = self.lens
        cd.sensor_width = 36
        if c.get("dof", True):
            cd.dof.use_dof = True
            cd.dof.aperture_fstop = c.get("fstop", 4.0)
        self.cam = bpy.data.objects.new("Camera", cd)
        link(self.cam)
        bpy.context.scene.camera = self.cam
        self.tgt = empty("cam_target")
        con = self.cam.constraints.new("TRACK_TO")
        con.target = self.tgt
        con.track_axis = "TRACK_NEGATIVE_Z"
        con.up_axis = "UP_Y"
        cd.dof.focus_object = self.tgt
        self.idle = c.get("idle_drift", True)

    def state(self, t, actions, cues, collect):
        pos, tgt, lens = list(self.pos), list(self.target), self.lens
        roll = 0.0
        for a in actions:
            if t < a["t"] and a["do"] not in ("shake",):
                # las acciones futuras no aplican, salvo para recoger sfx
                if collect:
                    self._cue(a, cues)
                continue
            dur = max(a.get("dur", 0.6), 1e-3)
            p = clamp01((t - a["t"]) / dur)
            e = ease(a.get("ease", "inout"), p)
            do = a["do"]
            if do == "move":
                pos = vlerp(pos, a.get("pos", pos), e)
                tgt = vlerp(tgt, a.get("target", tgt), e)
            elif do == "lens":
                lens = lerp(lens, a.get("to", lens), e)
            elif do == "punch_in":  # zoom rápido cómico (opcional: "target" para centrar a quien reacciona)
                k = ease("out", p) if a.get("hold", True) else math.sin(p * math.pi)
                lens = lerp(lens, lens * a.get("amount", 1.6), k)
                if "target" in a:
                    tgt = vlerp(tgt, a["target"], k)
            elif do == "orbit":
                ang = math.radians(a.get("angle", 90)) * e
                dx, dy = pos[0] - tgt[0], pos[1] - tgt[1]
                ca, sa = math.cos(ang), math.sin(ang)
                pos = [tgt[0] + dx * ca - dy * sa, tgt[1] + dx * sa + dy * ca, pos[2]]
            elif do == "shake":
                if a["t"] <= t < a["t"] + dur:
                    amp = a.get("amp", 0.06) * (1 - p)
                    pos = [pos[0] + amp * noise1(11, t * 4), pos[1], pos[2] + amp * noise1(17, t * 4)]
                    tgt = [tgt[0] + amp * 0.5 * noise1(5, t * 4), tgt[1], tgt[2] + amp * 0.5 * noise1(9, t * 4)]
            elif do == "follow":
                pass  # se resuelve fuera (necesita posiciones de actores)
            if collect:
                self._cue(a, cues)
        if self.idle:
            pos = [pos[0] + 0.03 * math.sin(t * 0.7), pos[1], pos[2] + 0.02 * math.sin(t * 0.9)]
        return pos, tgt, lens

    @staticmethod
    def _cue(a, cues):
        s = a.get("sfx", "auto")
        if s in (None, False):
            return
        name = {"punch_in": "whoosh_hit", "shake": "rumble", "orbit": None, "move": None}.get(a["do"])
        if isinstance(s, str) and s != "auto":
            name = s
        if name:
            cues.append({"t": a["t"], "name": name, "vol": a.get("vol", 0.7)})


# --------------------------------------------------------------------------- principal


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--out", required=True)
    ap.add_argument("--quality", default=None, choices=["preview", "draft", "final"])
    ap.add_argument("--stills", default=None, help="segundos separados por coma: renderiza solo esos instantes")
    ap.add_argument("--frames", default=None, help="rango a-b (1-indexado) para renderizar por partes")
    ap.add_argument("--save-blend", action="store_true")
    args = ap.parse_args([a for a in sys.argv[1:]])

    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    os.makedirs(args.out, exist_ok=True)
    here = os.path.dirname(os.path.abspath(__file__))
    font = os.path.join(here, "..", "assets", "fonts", "Inter-Black.otf")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    fps = spec.get("fps", 30)
    dur = spec.get("duration", 12)
    nframes = int(round(fps * dur))
    sc.render.fps = fps
    sc.frame_start, sc.frame_end = 1, nframes

    style = spec.get("style", {})
    build_stage(style)

    actors = {}
    for a in spec.get("actors", []):
        cls = {"character": Character, "prop": Prop, "array": ArrayActor, "model": Model,
               "group": Group}[a.get("type", "prop")]
        act = cls(a)
        act.build(font)
        actors[act.id] = act

    # jerarquía: actores hijos de otros (las posiciones pasan a ser relativas al padre)
    for aid, act in actors.items():
        par = act.spec.get("parent")
        if par:
            if par not in actors:
                raise ValueError(f"'{aid}' tiene parent inexistente '{par}'")
            act.root.parent = actors[par].squash if act.spec.get("parent_squash") else actors[par].root

    timeline = sorted(spec.get("timeline", []), key=lambda x: x["t"])
    by_actor = {k: [] for k in actors}
    cam_actions, bursts_spec = [], []
    for a in timeline:
        who = a.get("actor")
        if who == "camera":
            cam_actions.append(a)
        elif a["do"] == "burst":
            bursts_spec.append(a)
        elif who == "sfx" or (a["do"] == "sfx" and who is None):
            by_actor.setdefault("__sfx__", []).append(a)
        else:
            if who not in actors:
                raise ValueError(f"La acción {a} usa un actor inexistente '{who}'")
            by_actor[who].append(a)

    # si un actor parte con pop_in/fall, empieza invisible
    for aid, acts in by_actor.items():
        if aid in actors and acts and acts[0]["do"] in ("pop_in", "fall", "show", "fly_in"):
            actors[aid].visible_from_start = False

    cam = Cam(spec)
    bursts = [Burst(b, i, fps) for i, b in enumerate(bursts_spec)]

    # Parpadeos automáticos
    rnd = random.Random(spec.get("seed", 3))
    auto_blinks = {}
    for aid, act in actors.items():
        if isinstance(act, Character) and act.spec.get("idle", True):
            t, bl = rnd.uniform(0.8, 2.0), []
            while t < dur:
                bl.append(t)
                t += rnd.uniform(2.2, 4.0)
            auto_blinks[aid] = bl

    # Emotes: crear objetos de antemano
    for aid, acts in by_actor.items():
        for a in acts:
            if a["do"] == "emote" and aid in actors:
                actors[aid].emote_obj(a.get("symbol", "!"), a.get("color", "#FFD60A"))

    cues = []
    for a in by_actor.get("__sfx__", []):
        cues.append({"t": a["t"], "name": a.get("name", "pop"), "vol": a.get("vol", 0.8)})
    for b in bursts_spec:
        if b.get("sfx", "auto") not in (None, False):
            cues.append({"t": b["t"], "name": b.get("sfx") if b.get("sfx", "auto") != "auto" else "confetti",
                         "vol": b.get("vol", 0.8)})

    # Evaluar y poner keyframes en cada frame
    for fi in range(1, nframes + 1):
        t = (fi - 1) / fps
        collect = fi == 1
        for aid, act in actors.items():
            st = act.neutral()
            st["_t"] = t
            if isinstance(act, Character) and act.spec.get("idle", True):
                br = 1 + 0.025 * math.sin(t * 2.4 + hash(aid) % 7)
                st["sq"] = [1 / math.sqrt(br), 1 / math.sqrt(br), br]
                for bt in auto_blinks.get(aid, []):
                    if bt <= t <= bt + 0.14:
                        st["blink"] = 1 - abs((t - bt) - 0.07) / 0.07
            for a in by_actor.get(aid, []):
                first_entry = a is by_actor[aid][0] and a["do"] in ("pop_in", "fall", "fly_in")
                if t < a["t"] and not first_entry:
                    if collect:
                        apply_action(a, act.neutral(), -1, act, cues, True)
                    continue
                apply_action(a, st, t, act, cues, collect)
            act.apply(st)
            if st["color"] is not None:
                to, k, _ = st["color"]
                base = hex_to_lin(act.spec.get("color", "#FFFFFF"))
                for m in act.mats:
                    c = [lerp(x, y, k) for x, y in zip(base, hex_to_lin(to))]
                    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = c
                    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].keyframe_insert("default_value", frame=fi)
            elif act.mats and any(a["do"] == "color" for a in by_actor.get(aid, [])):
                for m in act.mats:
                    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = hex_to_lin(act.spec.get("color", "#FFFFFF"))
                    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].keyframe_insert("default_value", frame=fi)
            act.keys(fi)
        pos, tgt, lens = cam.state(t, cam_actions, cues, collect)
        # seguimiento de actor
        for a in cam_actions:
            if a["do"] == "follow" and a["t"] <= t <= a["t"] + a.get("dur", 999) and a.get("target_actor") in actors:
                r = actors[a["target_actor"]].root.location
                off = a.get("offset", [0, 0, 0.8])
                tgt = [r.x + off[0], r.y + off[1], r.z + off[2]]
                if a.get("move_camera", True):
                    pos = [pos[0] + r.x, pos[1] + r.y, pos[2]]
        cam.cam.location = pos
        cam.tgt.location = tgt
        cam.cam.data.lens = lens
        cam.cam.keyframe_insert("location", frame=fi)
        cam.tgt.keyframe_insert("location", frame=fi)
        cam.cam.data.keyframe_insert("lens", frame=fi)
        for b in bursts:
            b.apply(t, fi)

    # Interpolación lineal (ya tenemos un key por frame)
    for ob in bpy.data.objects:
        ad = ob.animation_data
        if ad and ad.action:
            try:
                for fc in ad.action.fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = "LINEAR"
            except AttributeError:
                pass  # Blender 5 usa slots/layers; un key por frame igual queda bien

    cues = [c for c in cues if 0 <= c["t"] < dur]
    cues.sort(key=lambda c: c["t"])
    with open(os.path.join(args.out, "sfx_cues.json"), "w") as f:
        json.dump(cues, f, indent=1)

    # Render
    q = args.quality or spec.get("quality", "draft")
    # (ancho, alto, samples). ~0.8 s por sample a 540x960 en 4 núcleos CPU.
    preset = {
        "preview": (432, 768, 4),
        "draft": (540, 960, 8),
        "final": (720, 1280, 12),
    }[q]
    r = sc.render
    r.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = spec.get("samples", preset[2])
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    c = sc.cycles
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 4, 2, 2
    c.transmission_bounces = c.transparent_max_bounces = 4
    c.caustics_reflective = c.caustics_refractive = False
    c.adaptive_threshold = 0.05
    try:
        c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        c.denoising_prefilter = "FAST"
    except Exception:
        pass
    sc.cycles.use_adaptive_sampling = True
    r.resolution_x, r.resolution_y = preset[0], preset[1]
    r.resolution_percentage = 100
    r.use_persistent_data = True
    r.image_settings.file_format = "PNG"
    r.film_transparent = False
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Punchy"
    except Exception:
        try:
            sc.view_settings.view_transform = "Standard"
        except Exception:
            pass
    if spec.get("motion_blur", True) and q == "final":
        r.use_motion_blur = True
        r.motion_blur_shutter = 0.4

    if args.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(args.out, "escena.blend"))

    if args.stills:
        for s in args.stills.split(","):
            s = float(s)
            fi = min(nframes, int(round(s * fps)) + 1)
            sc.frame_set(fi)
            r.filepath = os.path.join(args.out, f"still_{s:05.2f}s.png")
            bpy.ops.render.render(write_still=True)
            print(f"[scene] still {s}s -> {r.filepath}", flush=True)
        return

    a, b = 1, nframes
    if args.frames:
        a, b = [int(x) for x in args.frames.split("-")]
    for fi in range(a, b + 1):
        out = os.path.join(args.out, f"frame_{fi:04d}.png")
        if os.path.exists(out) and os.path.getsize(out) > 0:
            continue  # permite reanudar
        sc.frame_set(fi)
        r.filepath = out
        bpy.ops.render.render(write_still=True)
        print(f"[scene] frame {fi}/{nframes}", flush=True)


if __name__ == "__main__":
    main()
