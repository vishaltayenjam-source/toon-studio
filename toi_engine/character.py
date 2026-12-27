"""Bold iconic round-head TOI-style character builder using pure EMPTY pivots (zero armatures)."""

import math
import bpy
import bmesh
from mathutils import Euler, Vector

from toi_engine.shader import (
    DEFAULT_INK_HEX,
    apply_style,
    hex_to_linear_rgba,
    make_emissive_material,
    make_face_material,
    make_outline_material,
    make_toon_material,
    shade_hex,
)


def _new_empty(name, parent, loc, col):
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "PLAIN_AXES"
    empty.empty_display_size = 0.06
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


def _make_sphere(name, radius, scale_xyz, col, segs=32, rings=22):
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
        bm,
        geom=list(bm.edges),
        offset=min(bevel_w, max_b),
        segments=segs,
        affect="EDGES",
        clamp_overlap=True,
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


def _make_torus(name, major_r, minor_r, col, major_segs=28, minor_segs=14):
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
    """Curved wavy cozy hoodie drawstring tube (like TOI's chunky cyan strings)."""
    curve = bpy.data.curves.new(name, type="CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = 0.0155
    curve.bevel_resolution = 4
    curve.use_fill_caps = True
    sp = curve.splines.new("BEZIER")
    pts = [
        (side_sign * 0.068, -0.140, 0.375),
        (side_sign * 0.095, -0.185, 0.285),
        (side_sign * 0.060, -0.190, 0.195),
        (side_sign * 0.088, -0.188, 0.115),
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
    """Wide curved UV patch wrapping boldly across front (-Y) of the iconic round head."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    nu, nv = 18, 18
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


def _make_puff_hand(name, m_skin, m_out, col, side_sign):
    """Chunky expressive TOI-style cartoon mitten hand with distinct rounded thumb + 3 finger bumps."""
    hand = _new_empty(name, None, (0, 0, 0), col)
    palm = _make_rounded_box(f"{name}_Palm", (0.098, 0.068, 0.098), 0.028, col)
    apply_style(palm, m_skin, m_out, 0.0115)
    _attach(palm, hand, loc=(0.0, 0.0, -0.048))
    # Distinct rounded thumb
    thumb = _make_capsule_down(f"{name}_Thumb", 0.056, 0.026, 0.022, col, segs=14)
    apply_style(thumb, m_skin, m_out, 0.010)
    _attach(thumb, hand, loc=(-side_sign * 0.046, -0.014, -0.032), rot=Euler((0.0, -side_sign * math.radians(42), 0.0), "XYZ"))
    # Three chunky cute finger lobes so silhouettes read clearly
    for fi, fx in enumerate((-0.030, 0.0, 0.030)):
        flen = 0.056 if fi == 1 else 0.048
        fg = _make_capsule_down(f"{name}_F{fi}", flen, 0.020, 0.018, col, segs=12)
        apply_style(fg, m_skin, m_out, 0.0085)
        _attach(fg, hand, loc=(fx, -0.006, -0.088))
    return hand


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
):
    """Build bold iconic round-head TOI-style character with pure EMPTY pivot parenting.

    Total height ~1.36m with huge iconic round white-ivory head (~0.52m tall = 38% of height!),
    thick #241646 indigo-violet outlines, zero skinny neck gap, bold saturated hoodie/jacket,
    grounded chunky sneakers at EXACTLY Z = 0.000.
    """
    col = bpy.data.collections.new(f"Char_{char_id}")
    bpy.context.scene.collection.children.link(col)

    # Signature bold theatrical palettes matching TOI contrast while preserving distinct cast roles
    if style == "leo":
        head_hex, head_sh = "#FCF8F8", "#DECFE9"
        top_hex, top_sh = "#0B84D8", "#07539E"
        cord_hex, cord_sh = "#5CE1E6", "#239FB5"
        pants_hex, pants_sh = "#1E2540", "#12162A"
        shoe_accent = "#0B84D8"
        hair_hex = "#262D4A"
    elif style == "marco":
        head_hex, head_sh = "#FCF8F8", "#DECFE9"
        top_hex, top_sh = "#E11D48", "#9F1239"
        cord_hex, cord_sh = "#FDE047", "#CA8A04"
        pants_hex, pants_sh = "#232536", "#141624"
        shoe_accent = "#E11D48"
        hair_hex = "#5E3322"
    else:  # dad (Arthur)
        head_hex, head_sh = "#FAF4F2", "#D9C8DF"
        top_hex, top_sh = "#E08B2A", "#A85E14"
        cord_hex, cord_sh = "#FFF4E0", "#D6C4A8"
        pants_hex, pants_sh = "#3D342E", "#26201C"
        shoe_accent = "#8B5A2B"
        hair_hex = "#E8E6EE"

    m_out = make_outline_material(f"Mat_Outline_{char_id}", DEFAULT_INK_HEX)
    m_head = make_toon_material(f"Mat_Head_{char_id}", head_hex, head_sh, rim_strength=0.14, shadow_pos=0.36)
    m_hoodie = make_toon_material(f"Mat_Top_{char_id}", top_hex, top_sh, rim_strength=0.22, shadow_pos=0.38)
    m_pocket = make_toon_material(f"Mat_Pocket_{char_id}", shade_hex(top_hex, 0.88), top_sh, rim_strength=0.10)
    m_cord = make_toon_material(f"Mat_Cord_{char_id}", cord_hex, cord_sh, rim_strength=0.18)
    m_pants = make_toon_material(f"Mat_Pants_{char_id}", pants_hex, pants_sh, rim_strength=0.10)
    m_shoe_w = make_toon_material(f"Mat_ShoeW_{char_id}", "#FFFFFF", "#D8CEE4", rim_strength=0.10)
    m_shoe_a = make_toon_material(f"Mat_ShoeA_{char_id}", shoe_accent, shade_hex(shoe_accent, 0.72), rim_strength=0.14)
    m_hair = make_toon_material(f"Mat_Hair_{char_id}", hair_hex, shade_hex(hair_hex, 0.72), rim_strength=0.16)
    m_brass = make_toon_material(f"Mat_Brass_{char_id}", "#F5B841", "#B47A18", rim_strength=0.25)
    m_watch_glow = make_emissive_material(f"Mat_WatchGlow_{char_id}", watch_color, strength=1.7)
    m_face = make_face_material(f"Mat_Face_{char_id}", face_png_path)

    torso_w = 0.44 if style == "marco" else (0.42 if style == "dad" else 0.39)
    shoulder_w = torso_w * 0.50 + 0.015

    pivots = {}
    root = _new_empty(f"{char_id}_Root", None, location, col)
    root.rotation_euler = Euler((0.0, 0.0, math.radians(yaw_deg)), "XYZ")
    root.scale = (scale, scale, scale)
    pivots["root"] = root

    # Exact grounded vertical chain: Hips 0.48 -> Thigh 0.21 -> Knee 0.27 -> Shin 0.19 -> Foot 0.08 -> Sole bottom Z=0.00!
    hips = _new_empty(f"{char_id}_Hips", root, (0.0, 0.0, 0.48), col)
    pivots["hips"] = hips

    pelvis = _make_rounded_box(f"{char_id}_Pelvis", (torso_w * 0.88, 0.24, 0.16), 0.052, col)
    apply_style(pelvis, m_pants, m_out, 0.0145)
    _attach(pelvis, hips, loc=(0.0, 0.0, 0.03))

    torso = _new_empty(f"{char_id}_Torso", hips, (0.0, 0.0, 0.06), col)
    pivots["torso"] = torso

    # Chunky plush hoodie torso (compact bold hero proportion)
    t_box = _make_rounded_box(f"{char_id}_HoodieTorso", (torso_w, 0.275, 0.40), 0.082, col)
    apply_style(t_box, m_hoodie, m_out, 0.0155)
    _attach(t_box, torso, loc=(0.0, 0.0, 0.20))

    hem = _make_rounded_box(f"{char_id}_HoodieHem", (torso_w + 0.024, 0.290, 0.062), 0.024, col)
    apply_style(hem, m_hoodie, m_out, 0.014)
    _attach(hem, torso, loc=(0.0, 0.0, 0.022))

    # Kangaroo pocket with bold #241646 outline seam on FRONT (-Y!)
    pocket = _make_rounded_box(f"{char_id}_Pocket", (0.235, 0.045, 0.130), 0.018, col)
    apply_style(pocket, m_pocket, m_out, 0.012)
    _attach(pocket, torso, loc=(0.0, -0.140, 0.125))

    # Thick sculpted hood collar + cozy raised back hood fold
    collar = _make_torus(f"{char_id}_Collar", 0.145, 0.050, col)
    collar.scale = (1.18, 1.05, 0.85)
    apply_style(collar, m_hoodie, m_out, 0.014)
    _attach(collar, torso, loc=(0.0, 0.018, 0.395), rot=Euler((math.radians(10.0), 0.0, 0.0), "XYZ"))

    back_hood = _make_sphere(f"{char_id}_BackHood", 0.175, (1.12, 0.82, 0.72), col, 22, 14)
    apply_style(back_hood, m_hoodie, m_out, 0.014)
    _attach(back_hood, torso, loc=(0.0, 0.135, 0.385))

    # Chunky curved wavy drawstrings + rounded aglets (signature TOI hoodie touch!)
    if style != "dad":
        for side, sx in (("L", 1.0), ("R", -1.0)):
            ds = _make_curved_drawstring(f"{char_id}_Drawstring_{side}", sx, col)
            apply_style(ds, m_cord, m_out, 0.0085, smooth=False)
            _attach(ds, torso)
            ag = _make_sphere(f"{char_id}_Aglet_{side}", 0.022, (1.0, 1.0, 1.3), col, 12, 8)
            apply_style(ag, m_cord, m_out, 0.007)
            _attach(ag, torso, loc=(sx * 0.088, -0.188, 0.112))
    else:
        # Dad vest buttons down front
        for bz in (0.12, 0.22, 0.32):
            btn = _make_sphere(f"{char_id}_Btn_{bz}", 0.022, (1.0, 0.55, 1.0), col, 12, 8)
            apply_style(btn, m_brass, m_out, 0.006)
            _attach(btn, torso, loc=(0.0, -0.145, bz))

    # --- HEAD PIVOT (ZERO skinny neck gap — giant pure round ivory head nestles directly in collar!) ---
    head = _new_empty(f"{char_id}_Head", torso, (0.0, 0.0, 0.385), col)
    pivots["head"] = head

    h_rad = 0.260
    h_sphere = _make_sphere(f"{char_id}_HeadMesh", h_rad, (1.04, 0.98, 1.00), col, segs=36, rings=24)
    apply_style(h_sphere, m_head, m_out, 0.0175)  # BOLD signature comic ink outline!
    _attach(h_sphere, head, loc=(0.0, 0.0, 0.255))

    # Character silhouette identity touches (keeping pure iconic round head!)
    if style == "marco":
        # Bold sporty swept red/brown tuft right on crown
        t1 = _make_hair_tuft(f"{char_id}_Tuft1", m_hair, m_out, col, (0.11, 0.08, 0.09), (-18, -14, 10))
        _attach(t1, head, loc=(-0.03, -0.02, 0.525))
        t2 = _make_hair_tuft(f"{char_id}_Tuft2", m_hair, m_out, col, (0.085, 0.065, 0.075), (-12, 22, -16))
        _attach(t2, head, loc=(0.065, 0.0, 0.505))
    elif style == "dad":
        # Classic round spectacles framing BOTH eyes cleanly + fluffy mustache + white hair side tufts!
        for sx in (-1.0, 1.0):
            tuft = _make_hair_tuft(f"{char_id}_SideHair_{sx}", m_hair, m_out, col, (0.065, 0.085, 0.085))
            _attach(tuft, head, loc=(sx * 0.252, 0.02, 0.295))
            rim = _make_torus(f"{char_id}_Glass_{sx}", 0.086, 0.011, col, 24, 10)
            apply_style(rim, m_out, None, 0.0)
            _attach(rim, head, loc=(sx * 0.098, -0.270, 0.258), rot=Euler((math.radians(90), 0.0, 0.0), "XYZ"))
        bridge = _make_rounded_box(f"{char_id}_GlassBridge", (0.032, 0.014, 0.014), 0.004, col)
        apply_style(bridge, m_out, None, 0.0)
        _attach(bridge, head, loc=(0.0, -0.275, 0.262))
        # Plush curved mustache cleanly below eyes
        for sx in (-1.0, 1.0):
            mst = _make_sphere(f"{char_id}_Stache_{sx}", 0.052, (1.15, 0.44, 0.48), col, 16, 10)
            apply_style(mst, m_hair, m_out, 0.008)
            _attach(mst, head, loc=(sx * 0.048, -0.266, 0.160), rot=Euler((0.0, sx * math.radians(14), 0.0), "XYZ"))

    # Wide bold curved 2D face decal hugging front (-Y) of the pure round head (r_front=0.254 -> decal at 0.261!)
    face_patch = _make_curved_face_patch(f"{char_id}_FaceDecal", 0.270, 0.262, 0.260, col)
    apply_style(face_patch, m_face, None, thickness=0.0, smooth=True)
    _attach(face_patch, head, loc=(0.0, 0.0, 0.252))

    # --- CHUNKY ARMS & EXPRESSIVE PUFF HANDS ---
    for side, sx in (("L", 1.0), ("R", -1.0)):
        sh = _new_empty(f"{char_id}_Shoulder_{side}", torso, (sx * shoulder_w, 0.0, 0.315), col)
        pivots[f"shoulder_{side.lower()}"] = sh

        u_arm = _make_capsule_down(f"{char_id}_UpperArm_{side}", 0.20, 0.080, 0.072, col)
        apply_style(u_arm, m_hoodie, m_out, 0.014)
        _attach(u_arm, sh)

        el = _new_empty(f"{char_id}_Elbow_{side}", sh, (0.0, 0.0, -0.20), col)
        pivots[f"elbow_{side.lower()}"] = el

        f_arm = _make_capsule_down(f"{char_id}_ForeArm_{side}", 0.18, 0.072, 0.064, col)
        apply_style(f_arm, m_hoodie, m_out, 0.014)
        _attach(f_arm, el)

        cuff = _make_capsule_down(f"{char_id}_Cuff_{side}", 0.044, 0.069, 0.066, col)
        apply_style(cuff, m_hoodie, m_out, 0.012)
        _attach(cuff, el, loc=(0.0, 0.0, -0.145))

        if with_watch and side == "L":
            band = _make_torus(f"{char_id}_WatchBand", 0.072, 0.020, col, 22, 12)
            apply_style(band, m_brass, m_out, 0.0085)
            _attach(band, el, loc=(0.0, 0.0, -0.165))
            dial = _make_sphere(f"{char_id}_WatchDial", 0.052, (1.0, 0.45, 1.0), col, 18, 12)
            apply_style(dial, m_watch_glow, m_out, 0.008)
            _attach(dial, el, loc=(0.0, -0.075, -0.165))
            pivots["watch_dial_mat"] = m_watch_glow

        hand = _make_puff_hand(f"{char_id}_Hand_{side}", m_head, m_out, col, sx)
        hand.parent = el
        hand.parent_type = "OBJECT"
        hand.location = (0.0, 0.0, -0.180)
        pivots[f"hand_{side.lower()}"] = hand

    # --- CHUNKY LEGS & BOLD SNEAKERS (Exact floor contact Z = 0.000!) ---
    for side, sx in (("L", 1.0), ("R", -1.0)):
        hip = _new_empty(f"{char_id}_Hip_{side}", hips, (sx * 0.108, 0.0, 0.0), col)
        pivots[f"hip_{side.lower()}"] = hip

        thigh = _make_capsule_down(f"{char_id}_Thigh_{side}", 0.21, 0.088, 0.078, col)
        apply_style(thigh, m_pants, m_out, 0.014)
        _attach(thigh, hip)

        knee = _new_empty(f"{char_id}_Knee_{side}", hip, (0.0, 0.0, -0.21), col)
        pivots[f"knee_{side.lower()}"] = knee

        shin = _make_capsule_down(f"{char_id}_Shin_{side}", 0.19, 0.076, 0.068, col)
        apply_style(shin, m_pants, m_out, 0.014)
        _attach(shin, knee)

        foot = _new_empty(f"{char_id}_Foot_{side}", knee, (0.0, 0.0, -0.19), col)
        pivots[f"foot_{side.lower()}"] = foot

        # Sole height 0.044 -> center at -0.058 -> bottom at -0.080 -> WORLD Z = 0.48-0.21-0.19-0.08 = 0.000!
        sole = _make_rounded_box(f"{char_id}_ShoeSole_{side}", (0.145, 0.255, 0.044), 0.016, col)
        apply_style(sole, m_shoe_w, m_out, 0.0115)
        _attach(sole, foot, loc=(0.0, -0.048, -0.058))

        upper = _make_rounded_box(f"{char_id}_ShoeUpper_{side}", (0.134, 0.195, 0.078), 0.028, col)
        apply_style(upper, m_shoe_a, m_out, 0.0115)
        _attach(upper, foot, loc=(0.0, -0.022, -0.005))

        toe = _make_sphere(f"{char_id}_ShoeToe_{side}", 0.066, (1.02, 1.12, 0.64), col, 18, 12)
        apply_style(toe, m_shoe_w, m_out, 0.010)
        _attach(toe, foot, loc=(0.0, -0.118, -0.025))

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
