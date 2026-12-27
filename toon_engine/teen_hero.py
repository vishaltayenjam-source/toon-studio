import math
import bpy
import bmesh
from mathutils import Vector, Euler

PALETTE = {
    "skin":       (0.95, 0.77, 0.65, 1.0),
    "skin_sh":    (0.76, 0.55, 0.48, 1.0),
    "hair":       (0.16, 0.18, 0.25, 1.0),
    "hair_sh":    (0.09, 0.10, 0.16, 1.0),
    "hoodie":     (0.51, 0.83, 0.80, 1.0),
    "hoodie_sh":  (0.32, 0.59, 0.61, 1.0),
    "hoodie_in":  (0.28, 0.47, 0.50, 1.0),
    "pants":      (0.25, 0.27, 0.38, 1.0),
    "pants_sh":   (0.15, 0.16, 0.26, 1.0),
    "shoe_white": (0.95, 0.94, 0.92, 1.0),
    "shoe_sh":    (0.73, 0.71, 0.75, 1.0),
    "outline":    (0.17, 0.11, 0.24, 1.0),
    "spark":      (1.00, 0.84, 0.24, 1.0),
}


def make_outline_material(name="Mat_Outline"):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = PALETTE["outline"]
    emit.inputs["Strength"].default_value = 1.0
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_toon_material(name, base_rgba, shadow_rgba, rim_strength=0.18):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
    diff.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)

    s2rgb = nt.nodes.new("ShaderNodeShaderToRGB")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = shadow_rgba
    ramp.color_ramp.elements[1].position = 0.36
    ramp.color_ramp.elements[1].color = base_rgba

    # Subtle warm rim highlight
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.28
    rim_ramp = nt.nodes.new("ShaderNodeValToRGB")
    rim_ramp.color_ramp.interpolation = "CONSTANT"
    rim_ramp.color_ramp.elements[0].position = 0.0
    rim_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    rim_ramp.color_ramp.elements[1].position = 0.72
    rim_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "ADD"
    mix.inputs["Factor"].default_value = rim_strength
    mix.inputs["B"].default_value = (1.0, 0.94, 0.86, 1.0)

    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Strength"].default_value = 1.0

    nt.links.new(diff.outputs["BSDF"], s2rgb.inputs["Shader"])
    nt.links.new(s2rgb.outputs["Color"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix.inputs["A"])
    nt.links.new(lw.outputs["Facing"], rim_ramp.inputs["Fac"])
    nt.links.new(rim_ramp.outputs["Color"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_face_material(face_png_path):
    mat = bpy.data.materials.new(name="Mat_FaceDecal")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.name = "FaceTextureNode"
    tex.extension = "CLIP"
    if face_png_path:
        img = bpy.data.images.load(face_png_path, check_existing=True)
        tex.image = img

    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Strength"].default_value = 1.0
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")

    nt.links.new(tex.outputs["Color"], emit.inputs["Color"])
    nt.links.new(tex.outputs["Alpha"], mix.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
    nt.links.new(emit.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def _apply_style(obj, mat, outline_mat, thickness=0.0075, smooth=True):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    if outline_mat is not None and thickness > 0:
        obj.data.materials.append(outline_mat)
        mod = obj.modifiers.new(name="ToonOutline", type="SOLIDIFY")
        mod.thickness = thickness
        mod.offset = 1.0
        mod.use_flip_normals = True
        mod.material_offset = 1
    if smooth and obj.type == "MESH":
        for poly in obj.data.polygons:
            poly.use_smooth = True


def _link_obj(obj, col):
    col.objects.link(obj)
    return obj


def _make_sphere(name, radius, loc, scale, col, segs=24, rings=16):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.scale = scale
    return _link_obj(obj, col)


def _make_taper_limb(name, length, r_top, r_bot, col, axis="-Z", segs=20):
    """Builds a capsule limb with its top joint centered at local (0,0,0) so it NEVER detaches."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    sign = -1.0 if axis == "-Z" else 1.0
    # Top hemisphere cap at z=0, cylinder down to z=sign*length, bottom cap
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=r_bot if sign < 0 else r_top,
        radius2=r_top if sign < 0 else r_bot,
        depth=length,
    )
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.0, 0.0, sign * length * 0.5))
    # Add overlapping joint sphere at origin (0,0,0)
    res_top = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=12, radius=r_top * 1.02)
    # Add end sphere
    res_bot = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=12, radius=r_bot * 1.02)
    bmesh.ops.translate(bm, verts=res_bot["verts"], vec=(0.0, 0.0, sign * length))
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    return _link_obj(obj, col)


def _make_rounded_box(name, size_xyz, bevel_w, col):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=size_xyz)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel_w, segments=3, affect="EDGES")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    return _link_obj(obj, col)


def _make_hair_lock(name, length, width, thickness, bend, col):
    """Sculpted tapered low-poly hair wedge for swept bangs and crown spikes."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rows = 5
    ring_verts = []
    for i in range(rows):
        t = i / (rows - 1)
        w = width * (1.0 - 0.85 * (t ** 1.3))
        th = thickness * (1.0 - 0.85 * (t ** 1.2))
        z = -length * t
        y = -bend * (t ** 1.8)
        v0 = bm.verts.new((-w, y - th * 0.5, z))
        v1 = bm.verts.new((w, y - th * 0.5, z))
        v2 = bm.verts.new((w * 0.8, y + th * 0.5, z))
        v3 = bm.verts.new((-w * 0.8, y + th * 0.5, z))
        ring_verts.append((v0, v1, v2, v3))
    for i in range(rows - 1):
        r0, r1 = ring_verts[i], ring_verts[i + 1]
        for k in range(4):
            kn = (k + 1) % 4
            bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    bm.faces.new(ring_verts[0][::-1])
    bm.faces.new(ring_verts[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    return _link_obj(obj, col)


def _make_curved_face_patch(name, rx, ry, rz, col):
    """Curved UV-mapped patch hugging the front (-Y) of the squircle head."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    nu, nv = 12, 12
    grid = []
    for iv in range(nv + 1):
        v = iv / nv
        phi = math.radians(-30.0 + 54.0 * v)  # vertical sweep
        row = []
        for iu in range(nu + 1):
            u = iu / nu
            theta = math.radians(-38.0 + 76.0 * u)  # horizontal sweep
            x = rx * math.sin(theta) * math.cos(phi)
            y = -ry * math.cos(theta) * math.cos(phi)
            z = rz * math.sin(phi)
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for iv in range(nv):
        for iu in range(nu):
            f = bm.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))
            uvs = [(iu / nu, iv / nv), ((iu + 1) / nu, iv / nv), ((iu + 1) / nu, (iv + 1) / nv), (iu / nu, (iv + 1) / nv)]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    return _link_obj(obj, col)


def _parent_to_bone(obj, arm_obj, bone_name, loc=(0, 0, 0), rot=(0, 0, 0)):
    obj.parent = arm_obj
    obj.parent_type = "BONE"
    obj.parent_bone = bone_name
    # Blender BONE parenting places child at bone TAIL by default; offset -bone_length in Y to sit at bone HEAD
    eb_len = arm_obj.data.bones[bone_name].length
    obj.location = (loc[0], loc[1] - eb_len, loc[2])
    obj.rotation_euler = rot


def build_teen_hero(face_png_path, collection_name="TeenHero"):
    col = bpy.data.collections.new(collection_name)
    bpy.context.scene.collection.children.link(col)

    m_out = make_outline_material()
    m_skin = make_toon_material("Mat_Skin", PALETTE["skin"], PALETTE["skin_sh"], 0.14)
    m_hair = make_toon_material("Mat_Hair", PALETTE["hair"], PALETTE["hair_sh"], 0.22)
    m_hoodie = make_toon_material("Mat_Hoodie", PALETTE["hoodie"], PALETTE["hoodie_sh"], 0.18)
    m_hoodie_in = make_toon_material("Mat_HoodieIn", PALETTE["hoodie_in"], PALETTE["hoodie_sh"], 0.05)
    m_pants = make_toon_material("Mat_Pants", PALETTE["pants"], PALETTE["pants_sh"], 0.12)
    m_white = make_toon_material("Mat_ShoeWhite", PALETTE["shoe_white"], PALETTE["shoe_sh"], 0.10)
    m_face = make_face_material(face_png_path)
    m_spark = make_toon_material("Mat_Spark", PALETTE["spark"], (0.92, 0.68, 0.12, 1.0), 0.25)

    # --- 1. ARMATURE (Taller teenager proportions: ~1.72m total height) ---
    arm_data = bpy.data.armatures.new("TeenHero_Armature")
    arm_obj = bpy.data.objects.new("TeenHero_Rig", arm_data)
    col.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb = arm_data.edit_bones
    def add_bone(name, head, tail, parent=None):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent:
            b.parent = eb[parent]
        return b

    add_bone("Root", (0, 0, 0.0), (0, 0, 0.15))
    add_bone("Pelvis", (0, 0, 0.78), (0, 0, 0.90), "Root")
    add_bone("Torso", (0, 0, 0.90), (0, 0, 1.24), "Pelvis")
    add_bone("Neck", (0, 0, 1.24), (0, 0, 1.32), "Torso")
    add_bone("Head", (0, 0, 1.32), (0, 0, 1.66), "Neck")

    for side, sx in (("L", 1.0), ("R", -1.0)):
        add_bone(f"UpperArm.{side}", (sx * 0.20, 0, 1.19), (sx * 0.36, 0, 0.99), "Torso")
        add_bone(f"ForeArm.{side}",  (sx * 0.36, 0, 0.99), (sx * 0.49, 0, 0.80), f"UpperArm.{side}")
        add_bone(f"Hand.{side}",     (sx * 0.49, 0, 0.80), (sx * 0.56, 0, 0.70), f"ForeArm.{side}")
        add_bone(f"Thigh.{side}",    (sx * 0.105, 0, 0.78), (sx * 0.105, 0, 0.44), "Pelvis")
        add_bone(f"Shin.{side}",     (sx * 0.105, 0, 0.44), (sx * 0.105, 0, 0.12), f"Thigh.{side}")
        add_bone(f"Foot.{side}",     (sx * 0.105, 0, 0.12), (sx * 0.105, -0.16, 0.04), f"Shin.{side}")

    bpy.ops.object.mode_set(mode="OBJECT")

    # Helper to align a -Z limb along a bone's +Y axis (bone space: +Y is head->tail)
    rot_limb_to_bone = Euler((-math.pi / 2, 0.0, 0.0), "XYZ")

    # --- 2. HEAD, EARS, HAIR & FACE ---
    head_mesh = _make_rounded_box("Head_Mesh", (0.31, 0.29, 0.31), 0.115, col)
    _apply_style(head_mesh, m_skin, m_out, 0.008)
    _parent_to_bone(head_mesh, arm_obj, "Head", loc=(0.0, 0.155, 0.0))

    neck_mesh = _make_taper_limb("Neck_Mesh", 0.10, 0.058, 0.062, col, axis="-Z")
    _apply_style(neck_mesh, m_skin, m_out, 0.006)
    _parent_to_bone(neck_mesh, arm_obj, "Neck", loc=(0.0, 0.0, 0.0), rot=rot_limb_to_bone)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        ear = _make_sphere(f"Ear_{side}", 0.048, (0, 0, 0), (0.65, 0.55, 0.95), col, 16, 12)
        _apply_style(ear, m_skin, m_out, 0.006)
        _parent_to_bone(ear, arm_obj, "Head", loc=(sx * 0.162, 0.145, 0.01))

    # Hair cap dome
    hair_cap = _make_sphere("Hair_Cap", 0.175, (0, 0, 0), (1.03, 1.04, 0.96), col, 24, 16)
    _apply_style(hair_cap, m_hair, m_out, 0.0075)
    _parent_to_bone(hair_cap, arm_obj, "Head", loc=(0.0, 0.215, 0.025))

    # Swept front bangs + sideburns + top spikes (matches teen reference)
    bang_specs = [
        # (name, len, w, th, bend, loc_in_head_bone_xyz, rot_xyz)
        ("Bang_C1",   0.14, 0.048, 0.032, 0.035, (-0.01, 0.31, -0.14), (math.radians(102), math.radians(-12), math.radians(10))),
        ("Bang_L1",   0.13, 0.045, 0.030, 0.030, (0.075, 0.30, -0.13), (math.radians(100), math.radians(-22), math.radians(-18))),
        ("Bang_R1",   0.13, 0.042, 0.030, 0.030, (-0.085, 0.30, -0.12), (math.radians(98), math.radians(16), math.radians(22))),
        ("Side_L",    0.15, 0.036, 0.028, 0.015, (0.145, 0.24, -0.05), (math.radians(92), math.radians(-8), math.radians(-78))),
        ("Side_R",    0.15, 0.036, 0.028, 0.015, (-0.145, 0.24, -0.05), (math.radians(92), math.radians(8), math.radians(78))),
        ("Spike_Top1",0.12, 0.042, 0.028, 0.025, (-0.04, 0.34, 0.02),  (math.radians(-45), math.radians(15), math.radians(18))),
        ("Spike_Top2",0.11, 0.038, 0.026, 0.022, (0.06,  0.34, 0.04),  (math.radians(-50), math.radians(-18), math.radians(-15))),
        ("Spike_Back",0.10, 0.044, 0.030, 0.020, (0.00,  0.29, 0.14),  (math.radians(-125), 0.0, 0.0)),
    ]
    for bname, blen, bw, bth, bbend, bloc, brot in bang_specs:
        lock = _make_hair_lock(bname, blen, bw, bth, bbend, col)
        _apply_style(lock, m_hair, m_out, 0.006, smooth=False)
        _parent_to_bone(lock, arm_obj, "Head", loc=bloc, rot=brot)

    # Curved 2D face decal hugging front of head
    face_patch = _make_curved_face_patch("Face_Decal", 0.156, 0.150, 0.155, col)
    _apply_style(face_patch, m_face, None, thickness=0.0, smooth=True)
    # Head bone +Y is world +Z, bone +Z is world +Y -> rotate +90deg X so patch -Y faces world -Y
    _parent_to_bone(face_patch, arm_obj, "Head", loc=(0.0, 0.142, 0.0), rot=Euler((math.pi / 2, 0.0, 0.0), "XYZ"))

    # --- 3. HOODIE TORSO, COLLAR, POCKET, DRAWSTRINGS ---
    torso_box = _make_rounded_box("Hoodie_Torso", (0.37, 0.23, 0.38), 0.065, col)
    _apply_style(torso_box, m_hoodie, m_out, 0.008)
    _parent_to_bone(torso_box, arm_obj, "Torso", loc=(0.0, 0.16, 0.0))

    # Ribbed bottom hem
    hem = _make_rounded_box("Hoodie_Hem", (0.385, 0.242, 0.055), 0.022, col)
    _apply_style(hem, m_hoodie, m_out, 0.007)
    _parent_to_bone(hem, arm_obj, "Torso", loc=(0.0, -0.015, 0.0))

    # Front kangaroo pocket
    pocket = _make_rounded_box("Hoodie_Pocket", (0.21, 0.045, 0.115), 0.016, col)
    _apply_style(pocket, m_hoodie, m_out, 0.005)
    _parent_to_bone(pocket, arm_obj, "Torso", loc=(0.0, 0.075, -0.112))

    # Sculpted hood collar ring
    bpy.ops.mesh.primitive_torus_add(major_radius=0.105, minor_radius=0.036, major_segments=24, minor_segments=12)
    collar = bpy.context.active_object
    collar.name = "Hoodie_Collar"
    bpy.context.scene.collection.objects.unlink(collar)
    col.objects.link(collar)
    collar.scale = (1.15, 1.05, 0.85)
    _apply_style(collar, m_hoodie, m_out, 0.007)
    _parent_to_bone(collar, arm_obj, "Torso", loc=(0.0, 0.345, 0.015), rot=Euler((math.radians(78), 0.0, 0.0), "XYZ"))

    # Two vertical drawstrings
    for side, sx in (("L", 0.042), ("R", -0.042)):
        ds = _make_taper_limb(f"Drawstring_{side}", 0.125, 0.0085, 0.0095, col, axis="-Z", segs=10)
        _apply_style(ds, m_hoodie_in, m_out, 0.0035)
        _parent_to_bone(ds, arm_obj, "Torso", loc=(sx, 0.315, -0.118), rot=Euler((math.pi / 2, 0.0, 0.0), "XYZ"))

    # --- 4. ARMS & MITTEN HANDS (Anchored at exact bone heads -> zero detachment) ---
    for side, sx in (("L", 1.0), ("R", -1.0)):
        u_len = arm_obj.data.bones[f"UpperArm.{side}"].length
        f_len = arm_obj.data.bones[f"ForeArm.{side}"].length
        upper = _make_taper_limb(f"Sleeve_Upper_{side}", u_len, 0.068, 0.060, col, axis="-Z")
        _apply_style(upper, m_hoodie, m_out, 0.007)
        _parent_to_bone(upper, arm_obj, f"UpperArm.{side}", loc=(0, 0, 0), rot=rot_limb_to_bone)

        fore = _make_taper_limb(f"Sleeve_Fore_{side}", f_len, 0.058, 0.052, col, axis="-Z")
        _apply_style(fore, m_hoodie, m_out, 0.007)
        _parent_to_bone(fore, arm_obj, f"ForeArm.{side}", loc=(0, 0, 0), rot=rot_limb_to_bone)

        # Wrist cuff ring
        cuff = _make_taper_limb(f"Wrist_Cuff_{side}", 0.045, 0.056, 0.050, col, axis="-Z")
        _apply_style(cuff, m_hoodie, m_out, 0.006)
        _parent_to_bone(cuff, arm_obj, f"ForeArm.{side}", loc=(0, f_len - 0.045, 0), rot=rot_limb_to_bone)

        # Mitten hand (palm + thumb)
        palm = _make_rounded_box(f"Hand_Palm_{side}", (0.072, 0.042, 0.095), 0.018, col)
        _apply_style(palm, m_skin, m_out, 0.0055)
        _parent_to_bone(palm, arm_obj, f"Hand.{side}", loc=(0.0, 0.05, 0.0), rot=Euler((math.pi / 2, 0.0, 0.0), "XYZ"))

        thumb = _make_taper_limb(f"Hand_Thumb_{side}", 0.052, 0.018, 0.014, col, axis="-Z", segs=12)
        _apply_style(thumb, m_skin, m_out, 0.0045)
        _parent_to_bone(thumb, arm_obj, f"Hand.{side}", loc=(-sx * 0.025, 0.03, -0.015),
                        rot=Euler((-math.pi / 2, 0.0, sx * math.radians(38)), "XYZ"))

    # --- 5. PELVIS, CUFFED PANTS & CHUNKY SNEAKERS ---
    pelvis_box = _make_rounded_box("Pants_Pelvis", (0.33, 0.21, 0.16), 0.055, col)
    _apply_style(pelvis_box, m_pants, m_out, 0.0075)
    _parent_to_bone(pelvis_box, arm_obj, "Pelvis", loc=(0.0, 0.04, 0.0))

    for side, sx in (("L", 1.0), ("R", -1.0)):
        t_len = arm_obj.data.bones[f"Thigh.{side}"].length
        s_len = arm_obj.data.bones[f"Shin.{side}"].length

        thigh = _make_taper_limb(f"Leg_Thigh_{side}", t_len, 0.076, 0.068, col, axis="-Z")
        _apply_style(thigh, m_pants, m_out, 0.007)
        _parent_to_bone(thigh, arm_obj, f"Thigh.{side}", loc=(0, 0, 0), rot=rot_limb_to_bone)

        shin = _make_taper_limb(f"Leg_Shin_{side}", s_len, 0.066, 0.060, col, axis="-Z")
        _apply_style(shin, m_pants, m_out, 0.007)
        _parent_to_bone(shin, arm_obj, f"Shin.{side}", loc=(0, 0, 0), rot=rot_limb_to_bone)

        # Rolled-up ankle cuff
        acuff = _make_taper_limb(f"Ankle_Cuff_{side}", 0.052, 0.070, 0.070, col, axis="-Z")
        _apply_style(acuff, m_pants, m_out, 0.0065)
        _parent_to_bone(acuff, arm_obj, f"Shin.{side}", loc=(0, s_len - 0.055, 0), rot=rot_limb_to_bone)

        # Chunky sneaker (white sole + teal body + white toe cap)
        sole = _make_rounded_box(f"Shoe_Sole_{side}", (0.125, 0.235, 0.042), 0.015, col)
        _apply_style(sole, m_white, m_out, 0.006)
        _parent_to_bone(sole, arm_obj, f"Foot.{side}", loc=(0.0, 0.055, -0.065), rot=Euler((math.radians(-26), 0, 0), "XYZ"))

        upper_s = _make_rounded_box(f"Shoe_Upper_{side}", (0.115, 0.175, 0.078), 0.025, col)
        _apply_style(upper_s, m_hoodie, m_out, 0.006)
        _parent_to_bone(upper_s, arm_obj, f"Foot.{side}", loc=(0.0, 0.030, -0.020), rot=Euler((math.radians(-26), 0, 0), "XYZ"))

        toe = _make_sphere(f"Shoe_Toe_{side}", 0.056, (0, 0, 0), (1.02, 1.15, 0.65), col, 16, 12)
        _apply_style(toe, m_white, m_out, 0.005)
        _parent_to_bone(toe, arm_obj, f"Foot.{side}", loc=(0.0, 0.125, -0.035), rot=Euler((math.radians(-26), 0, 0), "XYZ"))

    # --- 6. FLOATING COMIC SPARK ICON (Pop-in prop) ---
    spark_mesh = bpy.data.meshes.new("ComicSpark")
    bm = bmesh.new()
    pts = [(0.0, 0.0, 0.0), (0.04, 0.0, 0.11), (0.06, 0.0, 0.04), (0.13, 0.0, 0.07), (0.06, 0.0, 0.0),
           (0.11, 0.0, -0.05), (0.03, 0.0, -0.02)]
    verts = [bm.verts.new(p) for p in pts]
    bm.faces.new(verts)
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.018)
    bm.to_mesh(spark_mesh)
    bm.free()
    spark_obj = bpy.data.objects.new("ComicSpark", spark_mesh)
    col.objects.link(spark_obj)
    _apply_style(spark_obj, m_spark, m_out, 0.005, smooth=False)
    spark_obj.location = (0.28, -0.06, 1.56)
    spark_obj.scale = (0.001, 0.001, 0.001)

    return arm_obj, m_face, spark_obj
