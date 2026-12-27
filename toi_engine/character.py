"""Zero-armature toon character builder using pure EMPTY pivot object parenting."""

import math
import bpy
import bmesh
from mathutils import Euler

from toi_engine.shader import (
    apply_style,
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


def _make_sphere(name, radius, scale_xyz, col, segs=24, rings=16):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius)
    bmesh.ops.scale(bm, verts=bm.verts, vec=scale_xyz)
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


def _make_capsule_down(name, length, r_top, r_bot, col, segs=20):
    """Capsule extending straight along local -Z from origin (0,0,0) to (0,0,-length)."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=r_bot,
        radius2=r_top,
        depth=length,
    )
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.0, 0.0, -length * 0.5))
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=10, radius=r_top * 1.01)
    bot = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=10, radius=r_bot * 1.01)
    bmesh.ops.translate(bm, verts=bot["verts"], vec=(0.0, 0.0, -length))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    return obj


def _make_hair_lock(name, length, width, thickness, bend_y, col):
    """Tapered stylized hair lock extending downward along -Z with optional forward/back curve."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rows = 5
    rings = []
    for i in range(rows):
        t = i / (rows - 1)
        w = width * (1.0 - 0.86 * (t ** 1.25))
        th = thickness * (1.0 - 0.84 * (t ** 1.2))
        z = -length * t
        y = bend_y * (t ** 1.65)
        v0 = bm.verts.new((-w, y - th * 0.5, z))
        v1 = bm.verts.new((w, y - th * 0.5, z))
        v2 = bm.verts.new((w * 0.82, y + th * 0.5, z))
        v3 = bm.verts.new((-w * 0.82, y + th * 0.5, z))
        rings.append((v0, v1, v2, v3))
    for i in range(rows - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(4):
            kn = (k + 1) % 4
            bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    return obj


def _make_curved_face_patch(name, rx, ry, rz, col):
    """Curved UV patch directly on the front (-Y) face of the head with outward normal facing -Y."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    nu, nv = 14, 14
    grid = []
    for iv in range(nv + 1):
        v = iv / nv
        phi = math.radians(-46.0 + 82.0 * v)
        row = []
        for iu in range(nu + 1):
            u = iu / nu
            theta = math.radians(-56.0 + 112.0 * u)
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


def _make_torus(name, major_r, minor_r, col, major_segs=24, minor_segs=12):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_r,
        minor_radius=minor_r,
        major_segments=major_segs,
        minor_segments=minor_segs,
    )
    obj = bpy.context.active_object
    obj.name = name
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def build_character(
    char_id,
    palette,
    face_png_path,
    scale=1.0,
    style="leo",
    with_watch=True,
    watch_color="#34D399",
    location=(0.0, 0.0, 0.0),
    yaw_deg=0.0,
):
    """Build a complete zero-armature toon character rig with EMPTY pivots.

    World convention: character faces -Y (towards default camera at Y < 0), +Z is UP,
    left side is +X (screen right when facing camera). Bottom of sneakers sits at EXACTLY Z = 0.0.
    """
    col = bpy.data.collections.new(f"Char_{char_id}")
    bpy.context.scene.collection.children.link(col)

    ink_hex = palette.get("outline", "#2B1B3D")
    m_out = make_outline_material(f"Mat_Outline_{char_id}", ink_hex)
    m_skin = make_toon_material(f"Mat_Skin_{char_id}", palette["skin"], shade_hex(palette["skin"], 0.80, (0.02, -0.04, -0.02)), 0.12)
    m_hair = make_toon_material(f"Mat_Hair_{char_id}", palette["hair"], shade_hex(palette["hair"], 0.65, (0.0, 0.0, 0.04)), 0.20)
    m_hoodie = make_toon_material(f"Mat_Top_{char_id}", palette["hoodie"], shade_hex(palette["hoodie"], 0.72, (-0.03, -0.02, 0.03)), 0.16)
    m_trim = make_toon_material(f"Mat_Trim_{char_id}", "#F5EFE6", "#CEC5B9", 0.06)
    m_pants = make_toon_material(f"Mat_Pants_{char_id}", palette["pants"], shade_hex(palette["pants"], 0.66, (0.0, 0.0, 0.04)), 0.10)
    m_shoe_w = make_toon_material(f"Mat_ShoeW_{char_id}", palette["shoes"], "#C2BCC4", 0.08)
    m_face = make_face_material(f"Mat_Face_{char_id}", face_png_path)
    m_brass = make_toon_material(f"Mat_Brass_{char_id}", "#E5B44C", "#A87424", 0.24)
    m_watch_glow = make_emissive_material(f"Mat_WatchGlow_{char_id}", watch_color, strength=1.55)

    # Shoulder width variation per character silhouette (tucked cleanly into torso)
    torso_w = 0.42 if style == "marco" else (0.39 if style == "dad" else 0.365)
    shoulder_w = torso_w * 0.50 + 0.005

    pivots = {}
    root = _new_empty(f"{char_id}_Root", None, location, col)
    root.rotation_euler = Euler((0.0, 0.0, math.radians(yaw_deg)), "XYZ")
    root.scale = (scale, scale, scale)
    pivots["root"] = root

    # Exact grounded vertical chain: Hips 0.78 -> Thigh 0.34 -> Knee 0.44 -> Shin 0.32 -> Foot 0.12 -> Sole bottom 0.00
    hips = _new_empty(f"{char_id}_Hips", root, (0.0, 0.0, 0.78), col)
    pivots["hips"] = hips

    pelvis = _make_rounded_box(f"{char_id}_Pelvis", (torso_w * 0.90, 0.215, 0.165), 0.045, col)
    apply_style(pelvis, m_pants, m_out, 0.0075)
    _attach(pelvis, hips, loc=(0.0, 0.0, 0.035))

    torso = _new_empty(f"{char_id}_Torso", hips, (0.0, 0.0, 0.09), col)
    pivots["torso"] = torso

    # Torso hoodie body + ribbed hem + FRONT (-Y!) kangaroo pocket + collar + FRONT (-Y!) drawstrings
    t_box = _make_rounded_box(f"{char_id}_HoodieTorso", (torso_w, 0.235, 0.39), 0.058, col)
    apply_style(t_box, m_hoodie, m_out, 0.008)
    _attach(t_box, torso, loc=(0.0, 0.0, 0.195))

    hem = _make_rounded_box(f"{char_id}_HoodieHem", (torso_w + 0.016, 0.246, 0.056), 0.018, col)
    apply_style(hem, m_hoodie, m_out, 0.007)
    _attach(hem, torso, loc=(0.0, 0.0, 0.012))

    pocket = _make_rounded_box(f"{char_id}_Pocket", (0.205, 0.042, 0.115), 0.014, col)
    apply_style(pocket, m_hoodie, m_out, 0.0055)
    _attach(pocket, torso, loc=(0.0, -0.118, 0.105))

    collar = _make_torus(f"{char_id}_Collar", 0.104, 0.034, col)
    collar.scale = (1.16, 1.04, 0.85)
    apply_style(collar, m_hoodie, m_out, 0.007)
    _attach(collar, torso, loc=(0.0, 0.008, 0.382), rot=Euler((math.radians(8.0), 0.0, 0.0), "XYZ"))

    for side, sx in (("L", 1.0), ("R", -1.0)):
        ds = _make_capsule_down(f"{char_id}_Drawstring_{side}", 0.125, 0.0085, 0.0095, col, segs=10)
        apply_style(ds, m_trim, m_out, 0.0038)
        _attach(ds, torso, loc=(sx * 0.044, -0.126, 0.345))

    # --- COMPACT NECK & SOLID PLUMP CARTOON HEAD ---
    neck = _new_empty(f"{char_id}_Neck", torso, (0.0, 0.0, 0.375), col)
    pivots["neck"] = neck
    neck_mesh = _make_capsule_down(f"{char_id}_NeckMesh", 0.060, 0.056, 0.064, col, segs=18)
    apply_style(neck_mesh, m_skin, m_out, 0.006)
    _attach(neck_mesh, neck, loc=(0.0, 0.0, 0.058))

    head = _new_empty(f"{char_id}_Head", neck, (0.0, 0.0, 0.048), col)
    pivots["head"] = head

    # Solid plump slightly-wide cartoon head sphere: front surface sits at y = -0.168
    h_box = _make_sphere(f"{char_id}_HeadMesh", 0.180, (1.03, 0.93, 0.98), col, segs=32, rings=22)
    apply_style(h_box, m_skin, m_out, 0.0085)
    _attach(h_box, head, loc=(0.0, 0.0, 0.165))

    for side, sx in (("L", 1.0), ("R", -1.0)):
        ear = _make_sphere(f"{char_id}_Ear_{side}", 0.046, (0.60, 0.50, 0.92), col, 16, 12)
        apply_style(ear, m_skin, m_out, 0.006)
        _attach(ear, head, loc=(sx * 0.182, 0.015, 0.155))

    # Hair cap dome hugging BACK (+Y) and CROWN (+Z) — zero face occlusion!
    hair_cap = _make_sphere(f"{char_id}_HairCap", 0.186, (1.05, 0.98, 0.90), col, 28, 18)
    apply_style(hair_cap, m_hair, m_out, 0.008)
    _attach(hair_cap, head, loc=(0.0, 0.036, 0.238))

    # Styled hair locks per character (bangs sit HIGH on forehead ABOVE eyebrows)
    if style == "dad":
        lock_specs = [
            ("Back", 0.12, 0.12, 0.045, 0.025, (0.0, 0.162, 0.21), (math.radians(-18), 0.0, 0.0)),
            ("SideL", 0.11, 0.036, 0.032, 0.01, (0.168, 0.025, 0.215), (math.radians(-5), 0.0, 0.0)),
            ("SideR", 0.11, 0.036, 0.032, 0.01, (-0.168, 0.025, 0.215), (math.radians(-5), 0.0, 0.0)),
        ]
        m_stache = _make_rounded_box(f"{char_id}_Mustache", (0.115, 0.032, 0.028), 0.010, col)
        apply_style(m_stache, m_hair, m_out, 0.0045)
        _attach(m_stache, head, loc=(0.0, -0.175, 0.098))
    elif style == "marco":
        lock_specs = [
            ("BangC", 0.088, 0.056, 0.034, -0.018, (0.0, -0.118, 0.335), (math.radians(-38), math.radians(-16), math.radians(10))),
            ("BangL", 0.084, 0.048, 0.030, -0.016, (0.085, -0.106, 0.326), (math.radians(-36), math.radians(-24), math.radians(-10))),
            ("BangR", 0.084, 0.048, 0.030, -0.016, (-0.085, -0.106, 0.326), (math.radians(-35), math.radians(22), math.radians(10))),
            ("SideL", 0.130, 0.035, 0.030, 0.010, (0.172, 0.012, 0.228), (math.radians(4), 0.0, 0.0)),
            ("SideR", 0.130, 0.035, 0.030, 0.010, (-0.172, 0.012, 0.228), (math.radians(4), 0.0, 0.0)),
            ("Top1",  0.125, 0.048, 0.034, -0.020, (0.0, 0.015, 0.388), (math.radians(-128), math.radians(-12), 0.0)),
        ]
    else:  # Leo
        lock_specs = [
            ("BangC", 0.084, 0.052, 0.032, -0.018, (-0.012, -0.122, 0.340), (math.radians(-36), math.radians(14), math.radians(8))),
            ("BangL", 0.078, 0.045, 0.028, -0.016, (0.084, -0.108, 0.328), (math.radians(-34), math.radians(-22), math.radians(-10))),
            ("BangR", 0.078, 0.045, 0.028, -0.016, (-0.088, -0.106, 0.324), (math.radians(-32), math.radians(20), math.radians(12))),
            ("SideL", 0.136, 0.034, 0.028, 0.010, (0.172, 0.008, 0.222), (math.radians(5), 0.0, 0.0)),
            ("SideR", 0.136, 0.034, 0.028, 0.010, (-0.172, 0.008, 0.222), (math.radians(5), 0.0, 0.0)),
            ("Top1",  0.122, 0.044, 0.030, 0.018, (-0.048, 0.010, 0.398), (math.radians(-136), math.radians(18), 0.0)),
            ("Top2",  0.112, 0.040, 0.028, 0.016, (0.060, 0.028, 0.392), (math.radians(-132), math.radians(-20), 0.0)),
            ("Back",  0.112, 0.050, 0.032, 0.022, (0.0, 0.168, 0.245), (math.radians(16), 0.0, 0.0)),
        ]

    for lname, llen, lw, lth, lbend, lloc, lrot in lock_specs:
        lock = _make_hair_lock(f"{char_id}_{lname}", llen, lw, lth, lbend, col)
        apply_style(lock, m_hair, m_out, 0.0058, smooth=False)
        _attach(lock, head, loc=lloc, rot=Euler(lrot, "XYZ"))

    # Curved 2D face decal hugging front (-Y) surface of plump sphere (r_front=0.167 -> decal at 0.175!)
    face_patch = _make_curved_face_patch(f"{char_id}_FaceDecal", 0.194, 0.175, 0.184, col)
    apply_style(face_patch, m_face, None, thickness=0.0, smooth=True)
    _attach(face_patch, head, loc=(0.0, 0.0, 0.155))

    # --- ARMS (Anchored cleanly at shoulders, extending straight down -Z) ---
    for side, sx in (("L", 1.0), ("R", -1.0)):
        sh = _new_empty(f"{char_id}_Shoulder_{side}", torso, (sx * shoulder_w, 0.0, 0.315), col)
        pivots[f"shoulder_{side.lower()}"] = sh

        u_arm = _make_capsule_down(f"{char_id}_UpperArm_{side}", 0.255, 0.068 if style == "marco" else 0.062, 0.056, col)
        apply_style(u_arm, m_hoodie, m_out, 0.007)
        _attach(u_arm, sh)

        el = _new_empty(f"{char_id}_Elbow_{side}", sh, (0.0, 0.0, -0.255), col)
        pivots[f"elbow_{side.lower()}"] = el

        f_arm = _make_capsule_down(f"{char_id}_ForeArm_{side}", 0.225, 0.056, 0.048, col)
        apply_style(f_arm, m_hoodie, m_out, 0.007)
        _attach(f_arm, el)

        cuff = _make_capsule_down(f"{char_id}_Cuff_{side}", 0.042, 0.053, 0.051, col)
        apply_style(cuff, m_hoodie, m_out, 0.006)
        _attach(cuff, el, loc=(0.0, 0.0, -0.180))

        # Brass Gravity Wristwatch on Left wrist (visible from front!)
        if with_watch and side == "L":
            band = _make_torus(f"{char_id}_WatchBand", 0.052, 0.014, col, 20, 10)
            apply_style(band, m_brass, m_out, 0.004)
            _attach(band, el, loc=(0.0, 0.0, -0.205))
            dial = _make_sphere(f"{char_id}_WatchDial", 0.032, (1.0, 0.45, 1.0), col, 16, 12)
            apply_style(dial, m_watch_glow, m_out, 0.0035)
            _attach(dial, el, loc=(0.0, -0.055, -0.205))
            pivots["watch_dial_mat"] = m_watch_glow

        hand = _new_empty(f"{char_id}_Hand_{side}", el, (0.0, 0.0, -0.225), col)
        pivots[f"hand_{side.lower()}"] = hand

        palm = _make_rounded_box(f"{char_id}_Palm_{side}", (0.068, 0.042, 0.088), 0.016, col)
        apply_style(palm, m_skin, m_out, 0.0055)
        _attach(palm, hand, loc=(0.0, 0.0, -0.045))

        thumb = _make_capsule_down(f"{char_id}_Thumb_{side}", 0.045, 0.016, 0.013, col, segs=10)
        apply_style(thumb, m_skin, m_out, 0.0045)
        _attach(thumb, hand, loc=(-sx * 0.030, -0.012, -0.025), rot=Euler((0.0, -sx * math.radians(32), 0.0), "XYZ"))

    # --- LEGS & GROUNDED CHUNKY SNEAKERS (Sole bottom sits EXACTLY at Z = 0.000) ---
    for side, sx in (("L", 1.0), ("R", -1.0)):
        hip = _new_empty(f"{char_id}_Hip_{side}", hips, (sx * 0.105, 0.0, 0.0), col)
        pivots[f"hip_{side.lower()}"] = hip

        thigh = _make_capsule_down(f"{char_id}_Thigh_{side}", 0.34, 0.075, 0.067, col)
        apply_style(thigh, m_pants, m_out, 0.0072)
        _attach(thigh, hip)

        knee = _new_empty(f"{char_id}_Knee_{side}", hip, (0.0, 0.0, -0.34), col)
        pivots[f"knee_{side.lower()}"] = knee

        shin = _make_capsule_down(f"{char_id}_Shin_{side}", 0.32, 0.066, 0.060, col)
        apply_style(shin, m_pants, m_out, 0.0072)
        _attach(shin, knee)

        acuff = _make_capsule_down(f"{char_id}_AnkleCuff_{side}", 0.048, 0.071, 0.071, col)
        apply_style(acuff, m_pants, m_out, 0.0065)
        _attach(acuff, knee, loc=(0.0, 0.0, -0.255))

        foot = _new_empty(f"{char_id}_Foot_{side}", knee, (0.0, 0.0, -0.32), col)
        pivots[f"foot_{side.lower()}"] = foot

        # Sole height 0.044 -> center at z = -0.098 -> bottom at -0.120 -> WORLD Z = 0.78-0.34-0.32-0.12 = 0.000!
        sole = _make_rounded_box(f"{char_id}_ShoeSole_{side}", (0.126, 0.240, 0.044), 0.015, col)
        apply_style(sole, m_shoe_w, m_out, 0.0062)
        _attach(sole, foot, loc=(0.0, -0.045, -0.098))

        upper = _make_rounded_box(f"{char_id}_ShoeUpper_{side}", (0.114, 0.175, 0.076), 0.024, col)
        apply_style(upper, m_hoodie, m_out, 0.0062)
        _attach(upper, foot, loc=(0.0, -0.025, -0.046))

        toe = _make_sphere(f"{char_id}_ShoeToe_{side}", 0.056, (1.02, 1.12, 0.64), col, 16, 12)
        apply_style(toe, m_shoe_w, m_out, 0.0052)
        _attach(toe, foot, loc=(0.0, -0.112, -0.068))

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


def set_watch_color(pivots, color_hex, strength=1.55):
    mat = pivots.get("watch_dial_mat")
    if mat is None:
        return
    for n in mat.node_tree.nodes:
        if n.type == "EMISSION":
            from toi_engine.shader import hex_to_linear_rgba
            n.inputs["Color"].default_value = hex_to_linear_rgba(color_hex)
            n.inputs["Strength"].default_value = strength


def apply_pose(pivots, pose):
    """Apply clean degree-based rotations to EMPTY pivots.

    pose dict keys: root_loc, root_scale, root_yaw, hips_rot, torso_rot, head_rot,
                    shoulder_l/r, elbow_l/r, hip_l/r, knee_l/r, foot_l/r
    """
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
