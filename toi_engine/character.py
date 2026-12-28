"""Bold iconic round-head TOI-style character builder (Rig v2) using pure EMPTY pivots (zero armatures).

Supports both legacy ep01 cast (`leo`, `marco`, `dad`) AND Look-Dev v2 cast (`kei`, `devon`, `extra_*`):
- True 1:1 spherical white head (#FCF8F8, cool-lavender cel shadow, crisp #241646 outline).
- Articulated 4-finger + thumb white hands supporting named pose presets:
  `idle`, `open_palm`, `point`, `fist`, `hands_behind_back`, `hold_napkin`, `check_watch`.
- `kei`: deep forest green hoodie (#14452F), muted emerald drawstrings (#2E8B57), dark slate pants
  (#252936), UV-mapped `kei_logo_decal.png` on chest, and optional sleek black-and-silver analog watch.
- `devon`: sculpted dark-brown spiky hair mesh, cream-and-forest-green varsity jacket (collared,
  buttoned, striped trim), dark pants, and sleek black-and-silver analog watch with ticking gold second hand.
"""

import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Vector

from toi_engine.shader import (
    DEFAULT_INK_HEX,
    apply_style,
    hex_to_linear_rgba,
    make_decal_material,
    make_emissive_material,
    make_face_material,
    make_outline_material,
    make_toon_material,
    shade_hex,
)


def _new_empty(name, parent, loc, col):
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "PLAIN_AXES"
    empty.empty_display_size = 0.05
    col.objects.link(empty)
    if parent is not None:
        empty.parent = parent
        empty.parent_type = "OBJECT"
    empty.location = loc
    return empty


def _attach(obj, parent, loc=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0)):
    obj.parent = parent
    obj.parent_type = "OBJECT"
    obj.location = loc
    obj.rotation_euler = rot
    obj.scale = scale
    return obj


def _make_sphere(name, radius, scale_xyz, col, segs=36, rings=24):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius)
    bmesh.ops.scale(bm, verts=bm.verts, vec=scale_xyz)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    return obj


def _make_rounded_box(name, size_xyz, bevel_w, col, segs=3):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=size_xyz)
    max_b = min(size_xyz) * 0.42
    bmesh.ops.bevel(
        bm, geom=list(bm.edges), offset=min(bevel_w, max_b),
        segments=segs, affect="EDGES", clamp_overlap=True,
    )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    return obj


def _make_cylinder(name, radius, depth, col, segs=28, bevel_w=0.0):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=radius, radius2=radius, depth=depth,
    )
    if bevel_w > 0.0:
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=bevel_w,
            segments=2, affect="EDGES", clamp_overlap=True,
        )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    return obj


def _make_capsule_down(name, length, r_top, r_bot, col, segs=22):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=r_bot, radius2=r_top, depth=length,
    )
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.0, 0.0, -length * 0.5))
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=12, radius=r_top * 1.01)
    bot = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=12, radius=r_bot * 1.01)
    bmesh.ops.translate(bm, verts=bot["verts"], vec=(0.0, 0.0, -length))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    return obj


def _make_torus(name, major_r, minor_r, col, major_segs=32, minor_segs=14):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_r, minor_radius=minor_r,
        major_segments=major_segs, minor_segments=minor_segs,
    )
    obj = bpy.context.active_object
    obj.name = name
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def _make_curved_drawstring(name, side_sign, col):
    """Curved cozy hoodie drawstring tube hanging cleanly down the front chest."""
    curve = bpy.data.curves.new(name, type="CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = 0.0115
    curve.bevel_resolution = 4
    curve.use_fill_caps = True
    sp = curve.splines.new("BEZIER")
    pts = [
        (side_sign * 0.068, -0.140, 0.378),
        (side_sign * 0.088, -0.168, 0.310),
        (side_sign * 0.072, -0.172, 0.240),
        (side_sign * 0.084, -0.170, 0.178),
    ]
    sp.bezier_points.add(len(pts) - 1)
    for i, co in enumerate(pts):
        bp = sp.bezier_points[i]
        bp.co = Vector(co)
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, curve)
    col.objects.link(obj)
    return obj


def _make_curved_face_patch(name, rx, ry, rz, col):
    """Wide curved UV patch wrapping boldly across front (-Y) of the true 1:1 round head."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    nu, nv = 20, 20
    grid = []
    for iv in range(nv + 1):
        v = iv / nv
        phi = math.radians(-42.0 + 84.0 * v)
        row = []
        for iu in range(nu + 1):
            u = iu / nu
            theta = math.radians(-46.0 + 92.0 * u)
            x = rx * math.sin(theta) * math.cos(phi)
            y = -ry * math.cos(theta) * math.cos(phi)
            z = rz * math.sin(phi)
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for iv in range(nv):
        for iu in range(nu):
            f = bm.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))
            uvs = [
                (iu / nu, iv / nv),
                ((iu + 1) / nu, iv / nv),
                ((iu + 1) / nu, (iv + 1) / nv),
                (iu / nu, (iv + 1) / nv),
            ]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    return obj


def _make_chest_logo_patch(name, width, height, y_front, z_center, col):
    """Slightly curved UV quad sitting cleanly on the front chest (-Y) of the hoodie."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    nu, nv = 8, 6
    grid = []
    for iv in range(nv + 1):
        v = iv / nv
        z = z_center - height * 0.5 + height * v
        row = []
        for iu in range(nu + 1):
            u = iu / nu
            x = -width * 0.5 + width * u
            # Subtle curvature hugging the rounded hoodie chest
            curve_y = 0.014 * ((u - 0.5) * 2.0) ** 2
            row.append(bm.verts.new((x, y_front + curve_y, z)))
        grid.append(row)
    for iv in range(nv):
        for iu in range(nu):
            f = bm.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))
            uvs = [
                (iu / nu, iv / nv),
                ((iu + 1) / nu, iv / nv),
                ((iu + 1) / nu, (iv + 1) / nv),
                (iu / nu, (iv + 1) / nv),
            ]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    return obj


def _make_articulated_hand(name, m_skin, m_out, col, side_sign):
    """Clean stylized 4-finger + thumb white hand with EMPTY pivot joints for posing."""
    hand = _new_empty(name, None, (0, 0, 0), col)
    palm = _make_rounded_box(f"{name}_Palm", (0.092, 0.056, 0.088), 0.022, col)
    apply_style(palm, m_skin, m_out, 0.0095)
    _attach(palm, hand, loc=(0.0, 0.0, -0.044))

    finger_pivots = {}
    # Thumb pivot on inner side
    th_piv = _new_empty(f"{name}_ThumbPiv", hand, (-side_sign * 0.046, -0.012, -0.036), col)
    th_mesh = _make_capsule_down(f"{name}_Thumb", 0.052, 0.020, 0.016, col, segs=12)
    apply_style(th_mesh, m_skin, m_out, 0.008)
    _attach(th_mesh, th_piv, rot=Euler((0.0, -side_sign * math.radians(36), 0.0), "XYZ"))
    finger_pivots["thumb"] = th_piv

    # 4 individual fingers: index (0), middle (1), ring (2), pinky (3)
    specs = [
        (-side_sign * 0.033, 0.056, 0.0145),  # index
        (-side_sign * 0.011, 0.064, 0.0150),  # middle
        (side_sign * 0.012,  0.058, 0.0142),  # ring
        (side_sign * 0.033,  0.046, 0.0130),  # pinky
    ]
    for fi, (fx, flen, frad) in enumerate(specs):
        fp = _new_empty(f"{name}_F{fi}Piv", hand, (fx, -0.004, -0.082), col)
        fm = _make_capsule_down(f"{name}_F{fi}", flen, frad, frad * 0.84, col, segs=12)
        apply_style(fm, m_skin, m_out, 0.0072)
        _attach(fm, fp)
        finger_pivots[f"f{fi}"] = fp

    return hand, finger_pivots


HAND_PRESETS = {
    # (thumb_rx, f0_rx, f1_rx, f2_rx, f3_rx, hand_rot_xyz)
    "idle":              (12, 18, 22, 26, 30, (0, 0, 0)),
    "open_palm":         (-8, -4, -2, 0, 4,   (0, 0, 0)),
    "point":             (35, -6, 78, 82, 86, (-12, 0, 0)),
    "fist":              (58, 92, 96, 98, 98, (0, 0, 0)),
    "hands_behind_back": (20, 28, 32, 34, 36, (10, 0, 0)),
    "hold_napkin":       (26, 38, 42, 40, 36, (-18, 0, 0)),
    "check_watch":       (14, 16, 18, 22, 24, (-10, 0, 0)),
}


def apply_hand_pose(pivots, side, preset="idle"):
    """Apply named articulated finger pose to 'l' or 'r' hand."""
    key = f"fingers_{side}"
    hand_piv = pivots.get(f"hand_{side}")
    fp = pivots.get(key)
    if not fp:
        return
    t_rx, f0, f1, f2, f3, hrot = HAND_PRESETS.get(preset, HAND_PRESETS["idle"])
    side_sign = 1.0 if side == "l" else -1.0
    if hand_piv is not None:
        hand_piv.rotation_euler = Euler(
            (math.radians(hrot[0]), math.radians(hrot[1] * side_sign), math.radians(hrot[2] * side_sign)),
            "XYZ",
        )
    fp["thumb"].rotation_euler = Euler((math.radians(-t_rx), math.radians(-side_sign * 14), 0.0), "XYZ")
    for idx, ang in enumerate((f0, f1, f2, f3)):
        fp[f"f{idx}"].rotation_euler = Euler((math.radians(-ang), 0.0, 0.0), "XYZ")


def _make_analog_watch(char_id, parent_elbow, col):
    """Sleek black-and-silver analog wristwatch with beveled metal bezel, navy dial, ticks, and gold second hand."""
    # Root watch pivot on wrist (-Y = outer wrist / dial facing camera cleanly!)
    watch_piv = _new_empty(f"{char_id}_WatchPivot", parent_elbow, (0.0, 0.0, -0.165), col)

    m_strap = make_toon_material(f"Mat_WStrap_{char_id}", "#1C2029", "#0D1017", rim_strength=0.12)
    m_steel = make_toon_material(f"Mat_WSteel_{char_id}", "#D7DEE8", "#8B95A5", rim_strength=0.35, shadow_pos=0.32)
    m_navy = make_emissive_material(f"Mat_WDial_{char_id}", "#0E1B33", strength=0.95)
    m_white = make_emissive_material(f"Mat_WTick_{char_id}", "#F8FAFC", strength=1.25)
    m_gold = make_emissive_material(f"Mat_WGold_{char_id}", "#F2B84B", strength=1.35)
    m_out = make_outline_material(f"Mat_WOut_{char_id}", DEFAULT_INK_HEX)

    # Thin black leather/silicone strap wrapping forearm cleanly (NO thick donut torus!)
    strap = _make_cylinder(f"{char_id}_WatchStrap", 0.068, 0.036, col, segs=28, bevel_w=0.004)
    apply_style(strap, m_strap, m_out, 0.0045)
    _attach(strap, watch_piv, loc=(0.0, 0.0, 0.0))

    # Case pivot facing -Y (front of wrist)
    face_piv = _new_empty(f"{char_id}_WatchFacePivot", watch_piv, (0.0, -0.072, 0.0), col)
    face_piv.rotation_euler = Euler((math.radians(90.0), 0.0, 0.0), "XYZ")

    # Slim brushed silver case + beveled outer bezel ring
    case = _make_cylinder(f"{char_id}_WatchCase", 0.044, 0.015, col, segs=36, bevel_w=0.003)
    apply_style(case, m_steel, m_out, 0.0032)
    _attach(case, face_piv, loc=(0.0, 0.0, 0.0))

    bezel = _make_torus(f"{char_id}_WatchBezel", 0.0405, 0.0042, col, major_segs=36, minor_segs=12)
    apply_style(bezel, m_steel, None, 0.0)
    _attach(bezel, face_piv, loc=(0.0, 0.0, 0.0075))

    # Small side crown
    crown = _make_cylinder(f"{char_id}_WatchCrown", 0.0065, 0.009, col, segs=16, bevel_w=0.001)
    apply_style(crown, m_steel, m_out, 0.0015)
    _attach(crown, face_piv, loc=(0.047, 0.0, 0.0), rot=Euler((0.0, math.radians(90), 0.0), "XYZ"))

    # Deep navy dial face
    dial = _make_cylinder(f"{char_id}_WatchDial", 0.0375, 0.004, col, segs=36)
    apply_style(dial, m_navy, None, 0.0)
    _attach(dial, face_piv, loc=(0.0, 0.0, 0.0065))

    # Crisp white hour (12) + minute ticks around dial rim
    for i in range(12):
        ang = math.radians(i * 30.0)
        is_cardinal = (i % 3 == 0)
        t_len = 0.0072 if is_cardinal else 0.0045
        t_w = 0.0024 if is_cardinal else 0.0013
        rad = 0.0315
        tick = _make_rounded_box(f"{char_id}_WTick_{i}", (t_w, t_len, 0.0016), 0.0003, col, segs=1)
        apply_style(tick, m_white, None, 0.0)
        _attach(
            tick, face_piv,
            loc=(math.sin(ang) * rad, math.cos(ang) * rad, 0.0090),
            rot=Euler((0.0, 0.0, -ang), "XYZ"),
        )

    # White hour hand (~10:10 aesthetic)
    hr_piv = _new_empty(f"{char_id}_WHourPiv", face_piv, (0.0, 0.0, 0.0098), col)
    hr_hand = _make_rounded_box(f"{char_id}_WHourHand", (0.0032, 0.019, 0.0014), 0.0004, col, segs=1)
    apply_style(hr_hand, m_white, None, 0.0)
    _attach(hr_hand, hr_piv, loc=(0.0, 0.0075, 0.0))
    hr_piv.rotation_euler = Euler((0.0, 0.0, math.radians(52.0)), "XYZ")

    # White minute hand
    min_piv = _new_empty(f"{char_id}_WMinPiv", face_piv, (0.0, 0.0, 0.0108), col)
    min_hand = _make_rounded_box(f"{char_id}_WMinHand", (0.0024, 0.028, 0.0012), 0.0003, col, segs=1)
    apply_style(min_hand, m_white, None, 0.0)
    _attach(min_hand, min_piv, loc=(0.0, 0.0115, 0.0))
    min_piv.rotation_euler = Euler((0.0, 0.0, math.radians(-58.0)), "XYZ")

    # Thin gold second hand (animated every frame on its own pivot!)
    sec_piv = _new_empty(f"{char_id}_WSecPiv", face_piv, (0.0, 0.0, 0.0120), col)
    sec_hand = _make_rounded_box(f"{char_id}_WSecHand", (0.0014, 0.035, 0.0010), 0.0002, col, segs=1)
    apply_style(sec_hand, m_gold, None, 0.0)
    _attach(sec_hand, sec_piv, loc=(0.0, 0.011, 0.0))

    # Gold center pin cap
    pin = _make_cylinder(f"{char_id}_WPin", 0.0032, 0.0035, col, segs=16)
    apply_style(pin, m_gold, None, 0.0)
    _attach(pin, face_piv, loc=(0.0, 0.0, 0.0118))

    return watch_piv, face_piv, sec_piv, m_navy


def _make_spiky_hair(char_id, head_piv, m_hair, m_out, col):
    """Sculpted dark-brown spiky hair mesh for Devon's iconic rival silhouette."""
    hair_piv = _new_empty(f"{char_id}_HairPiv", head_piv, (0.0, 0.01, 0.270), col)
    # Main hair cap sitting cleanly on upper/back half of the 1:1 round head (NEVER covers FaceDecal!)
    cap = _make_sphere(f"{char_id}_HairCap", 0.264, (1.01, 1.01, 0.72), col, segs=28, rings=16)
    apply_style(cap, m_hair, m_out, 0.013)
    _attach(cap, hair_piv, loc=(0.0, 0.032, 0.095), rot=Euler((math.radians(-18.0), 0.0, 0.0), "XYZ"))

    # Layered sculpted spikes sweeping up & across the crown
    spike_specs = [
        (0.00,  -0.06, 0.255, (0.058, 0.095, 0.140), (-36, 0, 8)),
        (-0.09, -0.04, 0.235, (0.055, 0.088, 0.125), (-28, -28, 16)),
        (0.10,  -0.04, 0.235, (0.055, 0.088, 0.125), (-28, 28, -14)),
        (-0.17,  0.00, 0.185, (0.052, 0.082, 0.110), (-14, -48, 22)),
        (0.17,   0.00, 0.185, (0.052, 0.082, 0.110), (-14, 48, -22)),
        (-0.04,  0.09, 0.245, (0.064, 0.095, 0.120), (24, -14, 0)),
        (0.07,   0.10, 0.235, (0.060, 0.090, 0.112), (28, 18, 0)),
    ]
    for idx, (sx, sy, sz, s_xyz, srot) in enumerate(spike_specs):
        sp = _make_sphere(f"{char_id}_Spike_{idx}", 1.0, s_xyz, col, segs=14, rings=10)
        apply_style(sp, m_hair, m_out, 0.011)
        _attach(sp, hair_piv, loc=(sx, sy, sz), rot=Euler([math.radians(a) for a in srot], "XYZ"))
    return hair_piv


def _make_hair_tuft(name, m_hair, m_out, col, size_xyz, rot_deg=(0, 0, 0)):
    tuft = _make_sphere(name, 1.0, size_xyz, col, segs=20, rings=14)
    apply_style(tuft, m_hair, m_out, 0.012)
    tuft.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
    return tuft


def build_character(
    char_id,
    palette=None,
    face_png_path=None,
    scale=1.0,
    style="leo",
    with_watch=True,
    watch_color="#34D399",
    location=(0.0, 0.0, 0.0),
    yaw_deg=0.0,
    logo_png_path=None,
):
    """Build bold iconic round-head TOI-style character with pure EMPTY pivot parenting."""
    col = bpy.data.collections.new(f"Char_{char_id}")
    bpy.context.scene.collection.children.link(col)

    is_varsity = (style == "devon")
    if style == "kei":
        head_hex, head_sh = "#FCF8F8", "#DDD0EA"
        top_hex, top_sh = "#14452F", "#0C2D1E"       # Deep forest green hoodie
        sleeve_hex, sleeve_sh = "#14452F", "#0C2D1E"
        cord_hex, cord_sh = "#2E8B57", "#1D5E3A"     # Muted emerald drawstrings
        pants_hex, pants_sh = "#252936", "#151822"   # Dark slate pants
        shoe_accent = "#1E6B47"
        hair_hex = "#1E2230"
    elif style == "devon":
        head_hex, head_sh = "#FCF8F8", "#DDD0EA"
        top_hex, top_sh = "#1B5038", "#103222"       # Forest green varsity body
        sleeve_hex, sleeve_sh = "#F2EBDC", "#CFC3AD" # Cream varsity sleeves
        cord_hex, cord_sh = "#F2EBDC", "#CFC3AD"
        pants_hex, pants_sh = "#232631", "#14161E"
        shoe_accent = "#1B5038"
        hair_hex = "#4A2B1D"                         # Dark brown spiky hair
    elif style == "leo":
        head_hex, head_sh = "#FCF8F8", "#DECFE9"
        top_hex, top_sh = "#0B84D8", "#07539E"
        sleeve_hex, sleeve_sh = top_hex, top_sh
        cord_hex, cord_sh = "#5CE1E6", "#239FB5"
        pants_hex, pants_sh = "#1E2540", "#12162A"
        shoe_accent = "#0B84D8"
        hair_hex = "#262D4A"
    elif style == "marco":
        head_hex, head_sh = "#FCF8F8", "#DECFE9"
        top_hex, top_sh = "#E11D48", "#9F1239"
        sleeve_hex, sleeve_sh = top_hex, top_sh
        cord_hex, cord_sh = "#FDE047", "#CA8A04"
        pants_hex, pants_sh = "#232536", "#141624"
        shoe_accent = "#E11D48"
        hair_hex = "#5E3322"
    elif style.startswith("extra"):
        head_hex, head_sh = "#F7F3F2", "#D9CCE4"
        top_hex, top_sh = (palette or ("#6B7E96", "#4B5A6E")) if isinstance(palette, tuple) else ("#6B7E96", "#4B5A6E")
        sleeve_hex, sleeve_sh = top_hex, top_sh
        cord_hex, cord_sh = "#DCE3EC", "#9AA6B5"
        pants_hex, pants_sh = "#2E3442", "#1C202A"
        shoe_accent = "#5A6B80"
        hair_hex = "#3E2C23"
    else:  # dad (Arthur)
        head_hex, head_sh = "#FAF4F2", "#D9C8DF"
        top_hex, top_sh = "#E08B2A", "#A85E14"
        sleeve_hex, sleeve_sh = top_hex, top_sh
        cord_hex, cord_sh = "#FFF4E0", "#D6C4A8"
        pants_hex, pants_sh = "#3D342E", "#26201C"
        shoe_accent = "#8B5A2B"
        hair_hex = "#E8E6EE"

    m_out = make_outline_material(f"Mat_Outline_{char_id}", DEFAULT_INK_HEX)
    m_head = make_toon_material(f"Mat_Head_{char_id}", head_hex, head_sh, rim_strength=0.14, shadow_pos=0.36)
    m_hoodie = make_toon_material(f"Mat_Top_{char_id}", top_hex, top_sh, rim_strength=0.20, shadow_pos=0.38)
    m_sleeve = make_toon_material(f"Mat_Sleeve_{char_id}", sleeve_hex, sleeve_sh, rim_strength=0.20, shadow_pos=0.38)
    m_pocket = make_toon_material(f"Mat_Pocket_{char_id}", shade_hex(top_hex, 0.86), top_sh, rim_strength=0.08)
    m_cord = make_toon_material(f"Mat_Cord_{char_id}", cord_hex, cord_sh, rim_strength=0.16)
    m_pants = make_toon_material(f"Mat_Pants_{char_id}", pants_hex, pants_sh, rim_strength=0.10)
    m_shoe_w = make_toon_material(f"Mat_ShoeW_{char_id}", "#FFFFFF", "#D8CEE4", rim_strength=0.10)
    m_shoe_a = make_toon_material(f"Mat_ShoeA_{char_id}", shoe_accent, shade_hex(shoe_accent, 0.72), rim_strength=0.14)
    m_hair = make_toon_material(f"Mat_Hair_{char_id}", hair_hex, shade_hex(hair_hex, 0.72), rim_strength=0.16)
    m_brass = make_toon_material(f"Mat_Brass_{char_id}", "#F5B841", "#B47A18", rim_strength=0.25)
    m_trim = make_toon_material(f"Mat_Trim_{char_id}", "#F2EBDC", "#C8BAA4", rim_strength=0.14)
    m_face = make_face_material(f"Mat_Face_{char_id}", face_png_path)

    torso_w = 0.43 if style in ("marco", "devon") else (0.42 if style == "dad" else 0.39)
    shoulder_w = torso_w * 0.50 + 0.015

    pivots = {}
    root = _new_empty(f"{char_id}_Root", None, location, col)
    root.rotation_euler = Euler((0.0, 0.0, math.radians(yaw_deg)), "XYZ")
    root.scale = (scale, scale, scale)
    pivots["root"] = root

    # Exact grounded vertical chain: Hips 0.48 -> Thigh 0.21 -> Knee 0.27 -> Shin 0.19 -> Foot 0.08 -> Sole Z=0.00!
    hips = _new_empty(f"{char_id}_Hips", root, (0.0, 0.0, 0.48), col)
    pivots["hips"] = hips

    pelvis = _make_rounded_box(f"{char_id}_Pelvis", (torso_w * 0.84, 0.22, 0.15), 0.050, col)
    apply_style(pelvis, m_pants, m_out, 0.0135)
    _attach(pelvis, hips, loc=(0.0, 0.0, 0.03))

    torso = _new_empty(f"{char_id}_Torso", hips, (0.0, 0.0, 0.06), col)
    pivots["torso"] = torso

    # Balanced TOI torso height (0.41m) with puffy soft shoulders
    t_box = _make_rounded_box(f"{char_id}_HoodieTorso", (torso_w, 0.265, 0.41), 0.082, col)
    apply_style(t_box, m_hoodie, m_out, 0.015)
    _attach(t_box, torso, loc=(0.0, 0.0, 0.205))

    if is_varsity:
        # Striped varsity waist band + snap buttons + collar trim
        hem = _make_rounded_box(f"{char_id}_VarsityHem", (torso_w + 0.020, 0.280, 0.052), 0.018, col)
        apply_style(hem, m_trim, m_out, 0.012)
        _attach(hem, torso, loc=(0.0, 0.0, 0.024))
        stripe = _make_rounded_box(f"{char_id}_VarsityStripe", (torso_w + 0.024, 0.284, 0.016), 0.005, col)
        apply_style(stripe, m_hoodie, None, 0.0)
        _attach(stripe, torso, loc=(0.0, 0.0, 0.024))
        # Cream front snap buttons
        for bz in (0.10, 0.175, 0.25, 0.325):
            btn = _make_sphere(f"{char_id}_VBtn_{bz}", 0.013, (1.0, 0.55, 1.0), col, 12, 8)
            apply_style(btn, m_trim, m_out, 0.0035)
            _attach(btn, torso, loc=(0.0, -0.136, bz))
        # Classic folded varsity rib collar
        collar = _make_torus(f"{char_id}_Collar", 0.140, 0.036, col)
        collar.scale = (1.16, 1.02, 0.72)
        apply_style(collar, m_trim, m_out, 0.0115)
        _attach(collar, torso, loc=(0.0, 0.015, 0.398), rot=Euler((math.radians(8.0), 0.0, 0.0), "XYZ"))
    else:
        hem = _make_rounded_box(f"{char_id}_HoodieHem", (torso_w + 0.020, 0.280, 0.056), 0.022, col)
        apply_style(hem, m_hoodie, m_out, 0.013)
        _attach(hem, torso, loc=(0.0, 0.0, 0.022))

        # Keep kangaroo pocket subtle on Kei so chest logo owns the spotlight!
        if style != "kei":
            pocket = _make_rounded_box(f"{char_id}_Pocket", (0.225, 0.042, 0.122), 0.016, col)
            apply_style(pocket, m_pocket, m_out, 0.011)
            _attach(pocket, torso, loc=(0.0, -0.134, 0.120))
        else:
            pocket = _make_rounded_box(f"{char_id}_Pocket", (0.215, 0.030, 0.095), 0.014, col)
            apply_style(pocket, m_pocket, m_out, 0.0085)
            _attach(pocket, torso, loc=(0.0, -0.130, 0.092))

        # Puffy layered hoodie collar + cozy raised back hood fold
        collar = _make_torus(f"{char_id}_Collar", 0.148, 0.052, col)
        collar.scale = (1.18, 1.06, 0.86)
        apply_style(collar, m_hoodie, m_out, 0.014)
        _attach(collar, torso, loc=(0.0, 0.018, 0.396), rot=Euler((math.radians(10.0), 0.0, 0.0), "XYZ"))

        back_hood = _make_sphere(f"{char_id}_BackHood", 0.180, (1.14, 0.84, 0.74), col, 22, 14)
        apply_style(back_hood, m_hoodie, m_out, 0.0135)
        _attach(back_hood, torso, loc=(0.0, 0.136, 0.392))

        if style not in ("dad",):
            for side, sx in (("L", 1.0), ("R", -1.0)):
                ds = _make_curved_drawstring(f"{char_id}_Drawstring_{side}", sx, col)
                apply_style(ds, m_cord, m_out, 0.0065, smooth=False)
                _attach(ds, torso)
                ag = _make_sphere(f"{char_id}_Aglet_{side}", 0.015, (1.0, 1.0, 1.3), col, 12, 8)
                apply_style(ag, m_cord, m_out, 0.005)
                _attach(ag, torso, loc=(sx * 0.084, -0.170, 0.175))
        else:
            for bz in (0.12, 0.22, 0.32):
                btn = _make_sphere(f"{char_id}_Btn_{bz}", 0.022, (1.0, 0.55, 1.0), col, 12, 8)
                apply_style(btn, m_brass, m_out, 0.006)
                _attach(btn, torso, loc=(0.0, -0.145, bz))

    # UV-mapped Meitei Mayek chest logo on Kei's deep forest green hoodie!
    if logo_png_path and Path(logo_png_path).is_file():
        m_logo = make_decal_material(f"Mat_Logo_{char_id}", logo_png_path, strength=0.98)
        logo_patch = _make_chest_logo_patch(f"{char_id}_ChestLogo", 0.195, 0.195, -0.138, 0.242, col)
        apply_style(logo_patch, m_logo, None, thickness=0.0, smooth=True)
        _attach(logo_patch, torso)

    # --- TRUE 1:1 SPHERICAL HEAD PIVOT (ZERO squashing ever!) ---
    head = _new_empty(f"{char_id}_Head", torso, (0.0, 0.0, 0.388), col)
    pivots["head"] = head

    h_rad = 0.258
    h_sphere = _make_sphere(f"{char_id}_HeadMesh", h_rad, (1.0, 1.0, 1.0), col, segs=40, rings=28)
    apply_style(h_sphere, m_head, m_out, 0.017)
    _attach(h_sphere, head, loc=(0.0, 0.0, 0.255))

    if style == "devon":
        _make_spiky_hair(char_id, head, m_hair, m_out, col)
    elif style == "marco":
        t1 = _make_hair_tuft(f"{char_id}_Tuft1", m_hair, m_out, col, (0.11, 0.08, 0.09), (-18, -14, 10))
        _attach(t1, head, loc=(-0.03, -0.02, 0.525))
        t2 = _make_hair_tuft(f"{char_id}_Tuft2", m_hair, m_out, col, (0.085, 0.065, 0.075), (-12, 22, -16))
        _attach(t2, head, loc=(0.065, 0.0, 0.505))
    elif style == "dad":
        for sx in (-1.0, 1.0):
            tuft = _make_hair_tuft(f"{char_id}_SideHair_{sx}", m_hair, m_out, col, (0.065, 0.085, 0.085))
            _attach(tuft, head, loc=(sx * 0.252, 0.02, 0.295))
            rim = _make_torus(f"{char_id}_Glass_{sx}", 0.086, 0.011, col, 24, 10)
            apply_style(rim, m_out, None, 0.0)
            _attach(rim, head, loc=(sx * 0.098, -0.270, 0.258), rot=Euler((math.radians(90), 0.0, 0.0), "XYZ"))
        bridge = _make_rounded_box(f"{char_id}_GlassBridge", (0.032, 0.014, 0.014), 0.004, col)
        apply_style(bridge, m_out, None, 0.0)
        _attach(bridge, head, loc=(0.0, -0.275, 0.262))
        for sx in (-1.0, 1.0):
            mst = _make_sphere(f"{char_id}_Stache_{sx}", 0.052, (1.15, 0.44, 0.48), col, 16, 10)
            apply_style(mst, m_hair, m_out, 0.008)
            _attach(mst, head, loc=(sx * 0.048, -0.266, 0.160), rot=Euler((0.0, sx * math.radians(14), 0.0), "XYZ"))

    # Wide bold curved 2D face decal hugging front (-Y) of the true 1:1 round head
    face_patch = _make_curved_face_patch(f"{char_id}_FaceDecal", 0.264, 0.264, 0.264, col)
    apply_style(face_patch, m_face, None, thickness=0.0, smooth=True)
    _attach(face_patch, head, loc=(0.0, 0.0, 0.255))

    # --- ARMS, SLEEK ANALOG WATCH & ARTICULATED 4-FINGER + THUMB HANDS ---
    for side, sx in (("L", 1.0), ("R", -1.0)):
        sh = _new_empty(f"{char_id}_Shoulder_{side}", torso, (sx * shoulder_w, 0.0, 0.320), col)
        pivots[f"shoulder_{side.lower()}"] = sh

        u_arm = _make_capsule_down(f"{char_id}_UpperArm_{side}", 0.20, 0.076, 0.068, col)
        apply_style(u_arm, m_sleeve, m_out, 0.013)
        _attach(u_arm, sh)

        el = _new_empty(f"{char_id}_Elbow_{side}", sh, (0.0, 0.0, -0.20), col)
        pivots[f"elbow_{side.lower()}"] = el

        f_arm = _make_capsule_down(f"{char_id}_ForeArm_{side}", 0.18, 0.068, 0.060, col)
        apply_style(f_arm, m_sleeve, m_out, 0.013)
        _attach(f_arm, el)

        cuff_mat = m_trim if is_varsity else m_sleeve
        cuff = _make_capsule_down(f"{char_id}_Cuff_{side}", 0.040, 0.064, 0.062, col)
        apply_style(cuff, cuff_mat, m_out, 0.0105)
        _attach(cuff, el, loc=(0.0, 0.0, -0.145))

        if with_watch and side == "L":
            if style in ("kei", "devon"):
                w_piv, w_face, w_sec, w_mat = _make_analog_watch(char_id, el, col)
                pivots["watch_pivot"] = w_piv
                pivots["watch_face_pivot"] = w_face
                pivots["watch_sec_hand"] = w_sec
                pivots["watch_dial_mat"] = w_mat
            else:
                m_watch_glow = make_emissive_material(f"Mat_WatchGlow_{char_id}", watch_color, strength=1.7)
                band = _make_torus(f"{char_id}_WatchBand", 0.072, 0.020, col, 22, 12)
                apply_style(band, m_brass, m_out, 0.0085)
                _attach(band, el, loc=(0.0, 0.0, -0.165))
                dial = _make_sphere(f"{char_id}_WatchDial", 0.052, (1.0, 0.45, 1.0), col, 18, 12)
                apply_style(dial, m_watch_glow, m_out, 0.008)
                _attach(dial, el, loc=(0.0, -0.075, -0.165))
                pivots["watch_dial_mat"] = m_watch_glow

        hand, f_pivs = _make_articulated_hand(f"{char_id}_Hand_{side}", m_head, m_out, col, sx)
        hand.parent = el
        hand.parent_type = "OBJECT"
        hand.location = (0.0, 0.0, -0.180)
        pivots[f"hand_{side.lower()}"] = hand
        pivots[f"fingers_{side.lower()}"] = f_pivs
        apply_hand_pose(pivots, side.lower(), "idle")

    # --- SLIM DARK PANTS & GROUNDED SNEAKERS (Exact floor contact Z = 0.000!) ---
    for side, sx in (("L", 1.0), ("R", -1.0)):
        hip = _new_empty(f"{char_id}_Hip_{side}", hips, (sx * 0.104, 0.0, 0.0), col)
        pivots[f"hip_{side.lower()}"] = hip

        thigh = _make_capsule_down(f"{char_id}_Thigh_{side}", 0.21, 0.078, 0.068, col)
        apply_style(thigh, m_pants, m_out, 0.013)
        _attach(thigh, hip)

        knee = _new_empty(f"{char_id}_Knee_{side}", hip, (0.0, 0.0, -0.21), col)
        pivots[f"knee_{side.lower()}"] = knee

        shin = _make_capsule_down(f"{char_id}_Shin_{side}", 0.19, 0.066, 0.058, col)
        apply_style(shin, m_pants, m_out, 0.013)
        _attach(shin, knee)

        foot = _new_empty(f"{char_id}_Foot_{side}", knee, (0.0, 0.0, -0.19), col)
        pivots[f"foot_{side.lower()}"] = foot

        sole = _make_rounded_box(f"{char_id}_ShoeSole_{side}", (0.140, 0.248, 0.044), 0.016, col)
        apply_style(sole, m_shoe_w, m_out, 0.011)
        _attach(sole, foot, loc=(0.0, -0.046, -0.058))

        upper = _make_rounded_box(f"{char_id}_ShoeUpper_{side}", (0.128, 0.188, 0.076), 0.026, col)
        apply_style(upper, m_shoe_a, m_out, 0.011)
        _attach(upper, foot, loc=(0.0, -0.020, -0.005))

        toe = _make_sphere(f"{char_id}_ShoeToe_{side}", 0.063, (1.02, 1.12, 0.64), col, 18, 12)
        apply_style(toe, m_shoe_w, m_out, 0.0095)
        _attach(toe, foot, loc=(0.0, -0.114, -0.025))

    pivots["face_mat"] = m_face
    pivots["collection"] = col
    return pivots


def set_expression(pivots, png_path):
    nt = pivots["face_mat"].node_tree
    node = nt.nodes.get("FaceTextureNode")
    if node is not None:
        img = bpy.data.images.load(str(png_path), check_existing=True)
        img.alpha_mode = "STRAIGHT"
        node.image = img


def set_watch_color(pivots, color_hex, strength=1.7):
    mat = pivots.get("watch_dial_mat")
    if mat is None:
        return
    for n in mat.node_tree.nodes:
        if n.type == "EMISSION":
            n.inputs["Color"].default_value = hex_to_linear_rgba(color_hex)
            n.inputs["Strength"].default_value = strength


def set_watch_second_angle(pivots, deg):
    sec = pivots.get("watch_sec_hand")
    if sec is not None:
        sec.rotation_euler = Euler((0.0, 0.0, math.radians(-deg)), "XYZ")


def apply_pose(pivots, pose):
    def _rot(key, pivot_name):
        if key in pose and pivot_name in pivots:
            rx, ry, rz = pose[key]
            pivots[pivot_name].rotation_euler = Euler(
                (math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ"
            )

    if "root_loc" in pose:
        pivots["root"].location = pose["root_loc"]
    if "root_scale" in pose:
        pivots["root"].scale = pose["root_scale"]
    if "root_yaw" in pose:
        r = pivots["root"].rotation_euler
        pivots["root"].rotation_euler = Euler((r.x, r.y, math.radians(pose["root_yaw"])), "XYZ")

    _rot("hips_rot", "hips")
    _rot("torso_rot", "torso")
    _rot("head_rot", "head")
    _rot("shoulder_l", "shoulder_l")
    _rot("shoulder_r", "shoulder_r")
    _rot("elbow_l", "elbow_l")
    _rot("elbow_r", "elbow_r")
    _rot("hip_l", "hip_l")
    _rot("hip_r", "hip_r")
    _rot("knee_l", "knee_l")
    _rot("knee_r", "knee_r")
    _rot("foot_l", "foot_l")
    _rot("foot_r", "foot_r")

    if "hand_l_preset" in pose:
        apply_hand_pose(pivots, "l", pose["hand_l_preset"])
    if "hand_r_preset" in pose:
        apply_hand_pose(pivots, "r", pose["hand_r_preset"])
