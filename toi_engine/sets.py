"""Rich painted storybook 3D sets (bedroom, kitchen, school_gym, city_bridge) — outline-free backgrounds so bold outlined characters POP."""

import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Euler

from toi_engine.shader import (
    DEFAULT_INK_HEX,
    apply_style,
    hex_to_linear_rgba,
    make_emissive_image_material,
    make_emissive_material,
    make_outline_material,
    make_painted_env_material,
    make_soft_env_material,
    make_sunbeam_material,
    make_toon_material,
)

TEX_DIR = Path(__file__).resolve().parent.parent / "episodes" / "ep01_8min" / "assets" / "textures"


def _tx(name):
    return TEX_DIR / name


def _box(name, size_xyz, loc, mat, col, out_mat=None, bevel=0.02, rot_deg=(0.0, 0.0, 0.0), thickness=0.0, smooth=False):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=size_xyz)
    if bevel > 0.0:
        max_b = min(size_xyz) * 0.40
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, max_b), segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
    col.objects.link(obj)
    apply_style(obj, mat, out_mat, thickness=thickness, smooth=smooth)
    return obj


def _plane_uv(name, w, h, loc, mat, col, rot_deg=(90.0, 0.0, 0.0)):
    """Single clean quad with exact 0..1 UVs (zero distortion for posters, windows, walls, floors!)."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    hw, hh = w * 0.5, h * 0.5
    v0 = bm.verts.new((-hw, -hh, 0.0))
    v1 = bm.verts.new((hw, -hh, 0.0))
    v2 = bm.verts.new((hw, hh, 0.0))
    v3 = bm.verts.new((-hw, hh, 0.0))
    f = bm.faces.new((v0, v1, v2, v3))
    for loop, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv_layer].uv = uv
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
    col.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def _cyl(name, radius, depth, loc, mat, col, out_mat=None, segs=20, rot_deg=(0.0, 0.0, 0.0), thickness=0.0):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius, radius2=radius, depth=depth)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
    col.objects.link(obj)
    apply_style(obj, mat, out_mat, thickness=thickness, smooth=True)
    return obj


def _sphere(name, radius, scale_xyz, loc, mat, col, segs=18, rings=12):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius)
    bmesh.ops.scale(bm, verts=bm.verts, vec=scale_xyz)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    col.objects.link(obj)
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def _add_plant(name, loc, col, scale=1.0):
    """Cozy potted monstera/leafy houseplant (outline-free painted background prop)."""
    m_pot = make_soft_env_material("Mat_EnvPot", "#C8724B", roughness=0.88)
    m_soil = make_soft_env_material("Mat_EnvSoil", "#5C4033", roughness=0.98)
    m_leaf1 = make_soft_env_material("Mat_EnvLeaf1", "#4C9A5A", roughness=0.82)
    m_leaf2 = make_soft_env_material("Mat_EnvLeaf2", "#68B66E", roughness=0.82)
    x, y, z = loc
    _cyl(f"{name}_Pot", 0.20 * scale, 0.34 * scale, (x, y, z + 0.17 * scale), m_pot, col, segs=16)
    _cyl(f"{name}_Rim", 0.23 * scale, 0.06 * scale, (x, y, z + 0.34 * scale), m_pot, col, segs=16)
    _cyl(f"{name}_Soil", 0.19 * scale, 0.04 * scale, (x, y, z + 0.32 * scale), m_soil, col, segs=14)
    for i in range(6):
        ang = i * (2 * math.pi / 6)
        lx = x + math.cos(ang) * 0.16 * scale
        ly = y + math.sin(ang) * 0.16 * scale
        lz = z + (0.58 + (i % 2) * 0.18) * scale
        leaf = _sphere(f"{name}_L{i}", 0.18 * scale, (0.85, 0.45, 1.35), (lx, ly, lz), m_leaf1 if i % 2 == 0 else m_leaf2, col)
        leaf.rotation_euler = Euler((math.radians(26 * math.sin(ang)), math.radians(-26 * math.cos(ang)), ang), "XYZ")


def _add_bookshelf(name, loc, col, rot_z=0.0):
    m_wood = make_soft_env_material("Mat_ShelfWood", "#D6A873", roughness=0.88)
    m_books = [
        make_soft_env_material("Mat_Bk1", "#E05A5A"),
        make_soft_env_material("Mat_Bk2", "#4E90CD"),
        make_soft_env_material("Mat_Bk3", "#F0B848"),
        make_soft_env_material("Mat_Bk4", "#6BB884"),
        make_soft_env_material("Mat_Bk5", "#9B72C2"),
    ]
    x, y, z = loc
    _box(f"{name}_Back", (1.65, 0.06, 0.92), (x, y + 0.18, z + 0.46), make_soft_env_material("Mat_ShelfBack", "#BD9162"), col, bevel=0.01)
    _box(f"{name}_Top", (1.72, 0.42, 0.06), (x, y, z + 0.92), m_wood, col, bevel=0.015)
    _box(f"{name}_Mid", (1.68, 0.40, 0.05), (x, y, z + 0.46), m_wood, col, bevel=0.012)
    _box(f"{name}_Bot", (1.72, 0.42, 0.06), (x, y, z + 0.06), m_wood, col, bevel=0.015)
    for sx in (-0.82, 0.0, 0.82):
        _box(f"{name}_Div_{sx}", (0.06, 0.40, 0.88), (x + sx, y, z + 0.48), m_wood, col, bevel=0.01)
    # Row of colorful books & toy cube
    for bi in range(7):
        bx = x - 0.68 + bi * 0.095
        bh = 0.24 + (bi % 3) * 0.045
        _box(f"{name}_Bk_{bi}", (0.075, 0.22, bh), (bx, y - 0.04, z + 0.48 + bh * 0.5), m_books[bi % len(m_books)], col, bevel=0.008)
    _box(f"{name}_Box1", (0.34, 0.30, 0.26), (x + 0.42, y - 0.02, z + 0.21), make_soft_env_material("Mat_Basket", "#D88EA6"), col, bevel=0.03)
    _box(f"{name}_Box2", (0.34, 0.30, 0.26), (x - 0.42, y - 0.02, z + 0.21), make_soft_env_material("Mat_Basket2", "#F2CE6B"), col, bevel=0.03)


def _add_cracks(name, center, radius, col, ink_mat, z_height=0.032):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rays = 12
    for i in range(rays):
        ang = (2.0 * math.pi * i) / rays + (i % 3) * 0.12
        r_len = radius * (0.65 + 0.35 * ((i * 7) % 5) / 4.0)
        w = 0.032
        nx, ny = -math.sin(ang) * w, math.cos(ang) * w
        dx, dy = math.cos(ang) * r_len, math.sin(ang) * r_len
        v0 = bm.verts.new((center[0] + nx, center[1] + ny, z_height))
        v1 = bm.verts.new((center[0] - nx, center[1] - ny, z_height))
        v2 = bm.verts.new((center[0] + dx - nx * 0.18, center[1] + dy - ny * 0.18, z_height))
        v3 = bm.verts.new((center[0] + dx + nx * 0.18, center[1] + dy + ny * 0.18, z_height))
        bm.faces.new((v0, v1, v2, v3))
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj.data.materials.append(ink_mat)
    return obj


def _add_sunbeam_shaft(name, loc, size_wh, col, color_hex="#FFF1B8", alpha=0.14, rot_deg=(0.0, 0.0, 0.0)):
    mat = make_sunbeam_material(f"Mat_{name}", color_hex=color_hex, alpha=alpha)
    return _plane_uv(name, size_wh[0], size_wh[1], loc, mat, col, rot_deg=rot_deg)


def setup_world_lighting(scene, bg_hex="#F5E6CF", bg_strength=0.65, sun_energy=2.5, sun_rot=(46.0, 18.0, -34.0), sun_hex="#FFF0CE"):
    world = bpy.data.worlds.new("ToonWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = hex_to_linear_rgba(bg_hex)
    bg.inputs["Strength"].default_value = bg_strength
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    sun_data = bpy.data.lights.new(name="KeySun", type="SUN")
    sun_data.energy = sun_energy
    sun_data.color = hex_to_linear_rgba(sun_hex)[:3]
    if hasattr(sun_data, "angle"):
        sun_data.angle = math.radians(5.0)
    sun_obj = bpy.data.objects.new(name="KeySun", object_data=sun_data)
    scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = Euler([math.radians(a) for a in sun_rot], "XYZ")

    # Soft cool sky bounce fill so shadows feel rich lavender-warm (never black!)
    fill_d = bpy.data.lights.new(name="BounceFill", type="AREA")
    fill_d.energy = 110.0
    fill_d.size = 5.0
    fill_d.color = hex_to_linear_rgba("#D6E4FF")[:3]
    fill_o = bpy.data.objects.new("BounceFill", fill_d)
    fill_o.location = (-3.2, -2.5, 2.8)
    fill_o.rotation_euler = Euler((math.radians(55.0), 0.0, math.radians(-40.0)), "XYZ")
    scene.collection.objects.link(fill_o)
    return sun_obj


def build_set(set_name, scene, cracked=False, night=False, fridge_lifted=False):
    col = bpy.data.collections.new(f"Set_{set_name}")
    scene.collection.children.link(col)
    m_hero_out = make_outline_material("Mat_PropOutline", DEFAULT_INK_HEX)
    m_ink = make_emissive_material("Mat_CrackInk", DEFAULT_INK_HEX, strength=0.35)

    if set_name == "bedroom":
        if night:
            setup_world_lighting(scene, bg_hex="#263056", bg_strength=0.55, sun_energy=1.35, sun_rot=(48.0, -14.0, -28.0), sun_hex="#9DB8FF")
            ld = bpy.data.lights.new("NightLampGlow", type="POINT")
            ld.energy = 180.0
            ld.color = hex_to_linear_rgba("#FFD088")[:3]
            ld.shadow_soft_size = 0.35
            lo = bpy.data.objects.new("NightLampGlow", ld)
            lo.location = (1.55, 1.35, 1.55)
            scene.collection.objects.link(lo)
            wall_tex = "wall_bedroom_night.png"
            win_tex = "win_night.png"
            clk_tex = "clock_1158.png"
        else:
            setup_world_lighting(scene, bg_hex="#F7E8D0", bg_strength=0.68, sun_energy=2.6, sun_rot=(44.0, 22.0, -34.0), sun_hex="#FFEFC4")
            wall_tex = "wall_bedroom.png"
            win_tex = "win_sunrise.png"
            clk_tex = "clock_659.png"

        # Painted textured wood planks + wainscoting walls (NO outlines on architecture!)
        m_floor = make_painted_env_material("Mat_WoodBed", _tx("wood_bedroom.png"), repeat_uv=(2.8, 2.2), emission_boost=0.06)
        m_wall = make_painted_env_material("Mat_WallBed", _tx(wall_tex), repeat_uv=(2.2, 1.0), emission_boost=0.10)
        m_side = make_painted_env_material("Mat_WallBedSide", _tx(wall_tex), repeat_uv=(1.6, 1.0), emission_boost=0.06)
        _plane_uv("Floor", 11.0, 8.5, (0.0, 0.4, 0.0), m_floor, col, rot_deg=(0.0, 0.0, 0.0))
        _plane_uv("BackWall", 9.6, 4.0, (0.0, 2.45, 2.0), m_wall, col, rot_deg=(90.0, 0.0, 0.0))
        _plane_uv("SideWallL", 7.2, 4.0, (-4.1, -0.2, 2.0), m_side, col, rot_deg=(90.0, 0.0, 90.0))
        _plane_uv("SideWallR", 7.2, 4.0, (4.1, -0.2, 2.0), m_side, col, rot_deg=(90.0, 0.0, -90.0))

        # Cozy illustrated rug
        m_rug = make_painted_env_material("Mat_RugBed", _tx("rug_bedroom.png"), emission_boost=0.08)
        _plane_uv("Rug", 3.4, 2.35, (0.0, 0.15, 0.012), m_rug, col, rot_deg=(0.0, 0.0, 0.0))

        # Window with painted sunrise/night view + wooden trim + soft curtains
        m_wframe = make_soft_env_material("Mat_WinWood", "#F2EAE0" if not night else "#5E6888")
        m_curtain = make_soft_env_material("Mat_Curtain", "#E8B088" if not night else "#3A466B")
        _box("WindowFrame", (2.35, 0.16, 1.85), (1.35, 2.38, 1.98), m_wframe, col, bevel=0.025)
        _plane_uv("WindowView", 2.08, 1.56, (1.35, 2.28, 1.98), make_emissive_image_material("Mat_WinView", _tx(win_tex), strength=1.18), col)
        _box("MullV", (0.06, 0.08, 1.58), (1.35, 2.26, 1.98), m_wframe, col, bevel=0.008)
        _box("MullH", (2.10, 0.08, 0.06), (1.35, 2.26, 1.98), m_wframe, col, bevel=0.008)
        _box("CurtainL", (0.34, 0.18, 2.15), (0.14, 2.24, 1.92), m_curtain, col, bevel=0.06)
        _box("CurtainR", (0.34, 0.18, 2.15), (2.56, 2.24, 1.92), m_curtain, col, bevel=0.06)

        if not night:
            _add_sunbeam_shaft("SunBeam1", (0.55, 0.45, 0.025), (1.85, 2.45), col, "#FFEFA8", alpha=0.14, rot_deg=(0.0, 0.0, -24.0))
            _add_sunbeam_shaft("SunBeamRay", (0.85, 1.35, 1.35), (2.25, 2.15), col, "#FFF3BD", alpha=0.08, rot_deg=(68.0, 12.0, -22.0))

        # 3 cozy framed posters on left wall area
        for pname, px, pz, pw, ph in [
            ("poster_planet.png", -2.35, 2.22, 0.72, 0.90),
            ("poster_smile.png", -1.42, 2.34, 0.62, 0.78),
            ("poster_sun.png", -0.62, 2.12, 0.56, 0.68),
        ]:
            _plane_uv(pname, pw, ph, (px, 2.36, pz), make_painted_env_material(f"Mat_{pname}", _tx(pname), emission_boost=0.14), col)

        # Cozy teal armchair (TOI nursery style!) on left midground
        m_sofa = make_soft_env_material("Mat_Armchair", "#1E9B8E", roughness=0.90)
        m_leg = make_soft_env_material("Mat_ChairLeg", "#A47244")
        _box("ChairSeat", (1.28, 0.96, 0.44), (-2.35, 1.48, 0.36), m_sofa, col, bevel=0.12)
        _box("ChairBack", (1.28, 0.28, 0.92), (-2.35, 1.88, 0.78), m_sofa, col, bevel=0.10)
        _box("ChairArmL", (0.24, 0.90, 0.62), (-2.92, 1.48, 0.52), m_sofa, col, bevel=0.08)
        _box("ChairArmR", (0.24, 0.90, 0.62), (-1.78, 1.48, 0.52), m_sofa, col, bevel=0.08)
        for lx in (-2.82, -1.88):
            for ly in (1.14, 1.78):
                _cyl(f"CLeg_{lx}_{ly}", 0.045, 0.20, (lx, ly, 0.10), m_leg, col, segs=10)

        # Bookshelf packed with colorful books + baskets right center-back!
        _add_bookshelf("BedShelf", (-0.42, 2.02, 0.0), col)

        # Cozy warm floor lamp behind right edge
        _cyl("LampPole", 0.025, 1.65, (2.25, 1.75, 0.825), make_soft_env_material("Mat_LampPole", "#7A5B40"), col, segs=10)
        _cyl("LampBase", 0.18, 0.06, (2.25, 1.75, 0.03), make_soft_env_material("Mat_LampBase", "#7A5B40"), col, segs=16)
        _cyl("LampShade", 0.26, 0.34, (2.25, 1.75, 1.66), make_emissive_material("Mat_Shade", "#FFE7A8" if night else "#F8DFA8", strength=1.25 if night else 0.72), col, segs=18)

        # Nightstand + digital clock (06:59 / 11:58) + potted monstera
        _box("Nightstand", (0.58, 0.48, 0.56), (-1.18, 1.62, 0.28), make_soft_env_material("Mat_NightWood", "#A87448"), col, bevel=0.03)
        _box("AlarmClock", (0.34, 0.16, 0.20), (-1.18, 1.60, 0.66), make_soft_env_material("Mat_ClockCase", "#2E3548"), col, bevel=0.025)
        _plane_uv("ClockScreen", 0.28, 0.14, (-1.18, 1.515, 0.66), make_emissive_image_material("Mat_ClockSc", _tx(clk_tex), strength=1.45), col)
        _add_plant("BedPlant", (2.68, 1.25, 0.0), col, scale=1.08)

        if cracked:
            _add_cracks("FloorCracks", (0.0, 0.0), 1.35, col, m_ink, z_height=0.032)

    elif set_name == "kitchen":
        setup_world_lighting(scene, bg_hex="#F7EAD4", bg_strength=0.68, sun_energy=2.5, sun_rot=(42.0, 20.0, -30.0), sun_hex="#FFF1CA")
        m_floor = make_painted_env_material("Mat_FloorKit", _tx("floor_kitchen.png"), repeat_uv=(2.4, 2.0), emission_boost=0.06)
        m_wall = make_painted_env_material("Mat_WallKit", _tx("wall_kitchen.png"), repeat_uv=(2.2, 1.0), emission_boost=0.10)
        _plane_uv("Floor", 11.0, 8.5, (0.0, 0.4, 0.0), m_floor, col, rot_deg=(0.0, 0.0, 0.0))
        _plane_uv("BackWall", 9.6, 4.0, (0.0, 2.45, 2.0), m_wall, col, rot_deg=(90.0, 0.0, 0.0))
        _plane_uv("SideWallL", 7.2, 4.0, (-4.1, -0.2, 2.0), m_wall, col, rot_deg=(90.0, 0.0, 90.0))
        _plane_uv("SideWallR", 7.2, 4.0, (4.1, -0.2, 2.0), m_wall, col, rot_deg=(90.0, 0.0, -90.0))

        # Big sunlit window above sink + sunbeam across tiled floor
        m_wf = make_soft_env_material("Mat_KitWF", "#F5ECE0")
        _box("KitWinFrame", (2.05, 0.14, 1.38), (-1.15, 2.38, 1.98), m_wf, col, bevel=0.025)
        _plane_uv("KitWinView", 1.80, 1.14, (-1.15, 2.29, 1.98), make_emissive_image_material("Mat_KitWV", _tx("win_sunrise.png"), strength=1.18), col)
        _add_sunbeam_shaft("KitBeam", (-0.55, 0.45, 0.025), (1.95, 2.25), col, "#FFF0B0", alpha=0.13, rot_deg=(0.0, 0.0, -18.0))

        # Framed art + floating upper shelf with jars/bowls
        _plane_uv("KitPoster", 0.58, 0.72, (0.55, 2.36, 2.15), make_painted_env_material("Mat_KitPost", _tx("poster_smile.png"), emission_boost=0.14), col)
        _box("UpperShelf", (1.25, 0.30, 0.05), (0.55, 2.25, 1.48), make_soft_env_material("Mat_KitShelf", "#D9A875"), col, bevel=0.012)
        for jx, col_hex in [(0.18, "#E06D53"), (0.55, "#F2C14E"), (0.90, "#64B6AC")]:
            _cyl(f"Jar_{jx}", 0.07, 0.18, (jx, 2.22, 1.59), make_soft_env_material(f"Mat_Jar_{jx}", col_hex), col, segs=12)

        # Mint kitchen cabinetry + wood drawers + countertop clutter (toaster, mugs, oranges, olive pot!)
        m_cab = make_soft_env_material("Mat_KitCab", "#5DA8A2")
        m_top = make_soft_env_material("Mat_KitTop", "#F5ECE0")
        m_handle = make_soft_env_material("Mat_Chrome", "#CBD5E1", roughness=0.4)
        _box("Counter", (3.85, 0.78, 0.90), (-0.82, 1.98, 0.45), m_cab, col, bevel=0.03)
        _box("CounterTop", (3.98, 0.86, 0.08), (-0.82, 1.98, 0.94), m_top, col, bevel=0.025)
        for dx in (-2.05, -1.25, -0.45, 0.35):
            _box(f"Drawer_{dx}", (0.64, 0.04, 0.24), (dx, 1.57, 0.68), make_soft_env_material("Mat_CabDoor", "#70BAB3"), col, bevel=0.015)
            _box(f"Pull_{dx}", (0.16, 0.05, 0.03), (dx, 1.54, 0.68), m_handle, col, bevel=0.008)

        # Cute red toaster + coffee mug + orange bowl
        _box("Toaster", (0.28, 0.20, 0.22), (-1.95, 1.88, 1.09), make_soft_env_material("Mat_Toaster", "#E05252"), col, bevel=0.03)
        _cyl("Mug1", 0.055, 0.11, (-1.45, 1.86, 1.03), make_soft_env_material("Mat_Mug", "#FACC15"), col, segs=12)
        _sphere("FruitBowl", 0.16, (1.1, 1.1, 0.45), (-0.35, 1.90, 1.03), make_soft_env_material("Mat_Bowl", "#F8FAFC"), col)
        for ox, oy in [(-0.41, 1.89), (-0.29, 1.90), (-0.35, 1.96)]:
            _sphere(f"Orange_{ox}", 0.058, (1, 1, 1), (ox, oy, 1.10), make_soft_env_material("Mat_Orange", "#F97316"), col)

        # Terracotta 40 kg olive pot (Easter egg hero prop!)
        _add_plant("OlivePot", (-0.98, 1.95, 0.96), col, scale=0.82)
        _add_plant("FloorPlant", (-2.95, 1.35, 0.0), col, scale=1.15)

        # Chunky retro cream fridge with sticky-note magnets (lifted & tilted in Shot 9!)
        m_fridge = make_soft_env_material("Mat_FridgeV4", "#FFF0D4", roughness=0.72)
        fr_pivot = bpy.data.objects.new("Fridge_Pivot", None)
        fr_pivot.location = (1.88, 1.72, 0.32 if fridge_lifted else 0.0)
        fr_pivot.rotation_euler = Euler((0.0, math.radians(11.0 if fridge_lifted else 0.0), 0.0), "XYZ")
        col.objects.link(fr_pivot)
        fb = _box("FridgeBody", (1.02, 0.88, 2.02), (0.0, 0.0, 1.01), m_fridge, col, out_mat=None, bevel=0.075, thickness=0.0)
        fb.parent = fr_pivot
        fd = _box("FridgeDiv", (1.04, 0.05, 0.035), (0.0, -0.43, 1.36), m_handle, col, bevel=0.01)
        fd.parent = fr_pivot
        fh = _box("FridgeHandle", (0.05, 0.08, 0.44), (-0.36, -0.47, 1.04), m_handle, col, bevel=0.015)
        fh.parent = fr_pivot
        for nx, nz, nc in [(-0.15, 1.62, "#FDE047"), (0.14, 1.56, "#93C5FD"), (0.05, 1.74, "#FCA5A5"), (0.20, 1.05, "#86EFAC")]:
            nt = _box(f"Note_{nx}_{nz}", (0.13, 0.02, 0.13), (nx, -0.45, nz), make_soft_env_material(f"Mat_Nt_{nc}", nc), col, bevel=0.005)
            nt.parent = fr_pivot

        if cracked:
            _add_cracks("KitchenCracks", (0.15, 0.10), 0.88, col, m_ink, z_height=0.025)

    elif set_name == "school_gym":
        setup_world_lighting(scene, bg_hex="#F4EAE0", bg_strength=0.68, sun_energy=2.4, sun_rot=(42.0, -20.0, 26.0), sun_hex="#FFF2D6")
        m_floor = make_painted_env_material("Mat_GymFloorV4", _tx("floor_gym.png"), repeat_uv=(2.2, 2.0), emission_boost=0.06)
        m_wall = make_soft_env_material("Mat_GymWallUpper", "#F3E8D8")
        m_wain = make_soft_env_material("Mat_GymWallLower", "#4A6D8C")
        _plane_uv("Floor", 16.0, 12.0, (0.0, 1.5, 0.0), m_floor, col, rot_deg=(0.0, 0.0, 0.0))
        _box("BackWallUpper", (16.0, 0.25, 5.0), (0.0, 3.65, 2.5), m_wall, col, bevel=0.0)
        _box("BackWallLower", (16.0, 0.28, 1.55), (0.0, 3.62, 0.775), m_wain, col, bevel=0.0)
        _box("WallStripe", (16.0, 0.30, 0.09), (0.0, 3.61, 1.56), make_soft_env_material("Mat_GymTrim", "#E05252"), col, bevel=0.01)

        # Glowing digital scoreboard ("MARCO 12.40 s | LEO 02.11 s")
        _plane_uv("Scoreboard", 3.15, 1.18, (0.15, 3.48, 2.65), make_emissive_image_material("Mat_Score", _tx("gym_scoreboard.png"), strength=1.12), col)

        # Hanging colorful championship pennants
        for pi, px in enumerate((-3.2, -2.5, -1.8, 2.1, 2.8, 3.5)):
            pc = ("#E11D48", "#0B84D8", "#F5B841")[pi % 3]
            _box(f"Pennant_{pi}", (0.42, 0.04, 0.62), (px, 3.49, 2.95), make_soft_env_material(f"Mat_Pen_{pc}", pc), col, bevel=0.01)

        # Row of slate-blue lockers (soft outline-free painted BG)
        m_lock = make_soft_env_material("Mat_LockerV4", "#557A9E")
        m_lock_d = make_soft_env_material("Mat_LockerTrim", "#3B5978")
        for i in range(6):
            lx = -3.0 + i * 0.58
            _box(f"Locker_{i}", (0.52, 0.48, 1.92), (lx, 3.22, 0.96), m_lock, col, bevel=0.025)
            _box(f"LockVent_{i}", (0.34, 0.04, 0.14), (lx, 2.97, 1.56), m_lock_d, col, bevel=0.008)
            _box(f"LockHdl_{i}", (0.04, 0.05, 0.18), (lx + 0.16, 2.96, 1.02), make_soft_env_material("Mat_Lh", "#E2E8F0"), col, bevel=0.008)

        # Wooden bleachers on right + orange cones
        for step in range(3):
            _box(f"Bleacher_{step}", (3.2, 0.58, 0.36 + step * 0.32), (2.55, 2.25 + step * 0.52, (0.36 + step * 0.32) * 0.5), make_soft_env_material("Mat_BleachV4", "#C19563"), col, bevel=0.025)
        for cx in (-1.95, 2.35):
            _cyl(f"Cone_{cx}", 0.12, 0.34, (cx, 1.35, 0.17), make_soft_env_material("Mat_Cone", "#F97316"), col, segs=12)

        # HERO PROP: Bold ink-outlined 250 kg anchor sled!
        m_sled = make_toon_material("Mat_SledV4", "#475569", "#283345", rim_strength=0.22)
        m_warn = make_toon_material("Mat_SledWarnV4", "#FACC15", "#B48308", rim_strength=0.20)
        _box("IronSledBase", (0.94, 0.78, 0.24), (1.30, 0.0, 0.12), m_sled, col, out_mat=m_hero_out, bevel=0.035, thickness=0.013)
        _box("IronSledPlate", (0.72, 0.62, 0.32), (1.30, 0.0, 0.38), m_sled, col, out_mat=m_hero_out, bevel=0.035, thickness=0.013)
        _box("IronSledStripe", (0.78, 0.64, 0.08), (1.30, 0.0, 0.24), m_warn, col, out_mat=m_hero_out, bevel=0.015, thickness=0.010)

    elif set_name == "city_bridge":
        setup_world_lighting(scene, bg_hex="#94A8C4", bg_strength=0.72, sun_energy=2.2, sun_rot=(48.0, 18.0, -34.0), sun_hex="#E2ECFF")
        m_road = make_painted_env_material("Mat_RoadV4", _tx("floor_asphalt.png"), repeat_uv=(2.5, 1.5), emission_boost=0.05)
        _plane_uv("BridgeRoad", 18.0, 10.0, (0.0, 0.2, 0.0), m_road, col, rot_deg=(0.0, 0.0, 0.0))

        # Big painted stormy sky backdrop with clouds & rain streaks
        _plane_uv("SkyBackdrop", 28.0, 14.0, (0.0, 16.5, 5.2), make_emissive_image_material("Mat_SkyBr", _tx("win_bridge.png"), strength=1.05), col)

        # Distant pastel city skyline + glowing lit windows
        m_c1 = make_soft_env_material("Mat_City1V4", "#64748B")
        m_c2 = make_soft_env_material("Mat_City2V4", "#7C8EA6")
        m_cw = make_emissive_material("Mat_CityLit", "#FDE68A", strength=1.1)
        for idx, (cx, cy, cw, ch) in enumerate([
            (-7.0, 12.2, 2.4, 7.2), (-4.0, 13.0, 2.8, 9.8), (-0.8, 13.5, 2.3, 6.2),
            (2.8, 12.8, 3.0, 8.8), (6.2, 13.0, 2.6, 7.4), (9.0, 13.5, 2.5, 5.6),
        ]):
            _box(f"CityB_{idx}", (cw, 1.8, ch), (cx, cy, ch * 0.5 - 2.2), m_c1 if idx % 2 == 0 else m_c2, col, bevel=0.0)
            _box(f"CityW_{idx}", (cw * 0.6, 0.05, 0.18), (cx, cy - 0.92, ch * 0.5), m_cw, col, bevel=0.0)

        # Streetlamps + glowing amber bulbs + yellow guardrail
        for sx in (-3.6, 0.8, 4.4):
            _cyl(f"Pole_{sx}", 0.07, 3.8, (sx, 3.0, 1.9), make_soft_env_material("Mat_LampP", "#475569"), col, segs=10)
            _sphere(f"Bulb_{sx}", 0.16, (1, 1, 1), (sx, 2.65, 3.72), make_emissive_material("Mat_SLight", "#FEF08A", strength=1.6), col)
        m_rail = make_soft_env_material("Mat_RailV4", "#EAB308")
        m_post = make_soft_env_material("Mat_PostV4", "#475569")
        for px in (-4.0, -2.5, -1.0, 3.2, 4.7):
            _box(f"RPost_{px}", (0.14, 0.14, 0.95), (px, 2.8, 0.475), m_post, col, bevel=0.015)
        _box("GuardRailL", (4.5, 0.12, 0.24), (-2.6, 2.8, 0.82), m_rail, col, bevel=0.015)
        _box("GuardRailR", (2.6, 0.12, 0.24), (4.0, 2.8, 0.82), m_rail, col, bevel=0.015)

        # HERO PROP: Bold ink-outlined tilted yellow school bus!
        m_bus = make_toon_material("Mat_BusY", "#FACC15", "#C49108", rim_strength=0.22)
        m_win = make_toon_material("Mat_BusG", "#334155", "#1E293B", rim_strength=0.18)
        m_tire = make_toon_material("Mat_BusT", "#1F2937", "#0F172A", rim_strength=0.08)
        m_str = make_toon_material("Mat_BusS", "#1E293B", "#0F172A", rim_strength=0.06)
        m_head = make_emissive_material("Mat_BusH", "#FEF9C3", strength=1.8)
        bus_empty = bpy.data.objects.new("SchoolBus_Pivot", None)
        bus_empty.location = (2.25, 2.25, 0.82)
        bus_empty.rotation_euler = Euler((math.radians(6.0), math.radians(-18.0), math.radians(-78.0)), "XYZ")
        col.objects.link(bus_empty)

        bb = _box("BusBody", (1.84, 4.45, 1.76), (0.0, 0.0, 0.56), m_bus, col, out_mat=m_hero_out, bevel=0.14, thickness=0.018)
        bb.parent = bus_empty
        bs = _box("BusStripe", (1.90, 4.30, 0.18), (0.0, 0.0, 0.34), m_str, col, out_mat=m_hero_out, bevel=0.02, thickness=0.010)
        bs.parent = bus_empty
        for wy in (-1.25, -0.42, 0.42, 1.25):
            bw = _box(f"BusWin_{wy}", (1.90, 0.62, 0.58), (0.0, wy, 0.90), m_win, col, out_mat=m_hero_out, bevel=0.03, thickness=0.010)
            bw.parent = bus_empty
        for hx in (-0.58, 0.58):
            hl = _cyl(f"Headlight_{hx}", 0.14, 0.08, (hx, -2.23, 0.26), m_head, col, out_mat=m_hero_out, segs=12, rot_deg=(90.0, 0.0, 0.0), thickness=0.008)
            hl.parent = bus_empty
        for wx in (-0.90, 0.90):
            for wy in (-1.35, 1.28):
                wh = _cyl(f"BusWheel_{wx}_{wy}", 0.40, 0.26, (wx, wy, -0.26), m_tire, col, out_mat=m_hero_out, segs=18, rot_deg=(0.0, 90.0, 0.0), thickness=0.012)
                wh.parent = bus_empty

        # Taut steel tow-cable from bus front to Leo's hands
        m_cable = make_toon_material("Mat_CableV4", "#334155", "#1E293B", rim_strength=0.14)
        _cyl("TowCable", 0.032, 2.35, (0.65, 0.72, 0.78), m_cable, col, out_mat=m_hero_out, segs=10, rot_deg=(88.0, 0.0, -56.0), thickness=0.008)

        if cracked:
            _add_cracks("BridgeCrater", (-0.25, -0.15), 1.50, col, m_ink, z_height=0.024)

    elif set_name == "school_courtyard":
        # Bright warm-sunlit outdoor lunch courtyard (crisp directional shadows + lush bokeh background!)
        setup_world_lighting(
            scene,
            bg_hex="#CBE7FF",
            bg_strength=0.72,
            sun_energy=3.0,
            sun_rot=(42.0, 24.0, -38.0),
            sun_hex="#FFF1C9",
        )
        # Warm stone courtyard ground + subtle paving grid lines (outline-free so characters POP!)
        m_ground = make_soft_env_material("Mat_CourtGround", "#E6D8C5", roughness=0.95, emission_boost=0.04)
        m_grout = make_soft_env_material("Mat_CourtGrout", "#CEBEA8", roughness=0.98, emission_boost=0.02)
        m_grass = make_soft_env_material("Mat_CourtGrass", "#6EBA68", roughness=0.92, emission_boost=0.04)
        _box("CourtGround", (24.0, 22.0, 0.10), (0.0, 3.0, -0.05), m_ground, col, bevel=0.0)
        for gx in range(-6, 7, 2):
            _box(f"GroutX_{gx}", (0.04, 16.0, 0.012), (float(gx), 3.0, 0.002), m_grout, col, bevel=0.0)
        for gy in range(-2, 10, 2):
            _box(f"GroutY_{gy}", (16.0, 0.04, 0.012), (0.0, float(gy), 0.002), m_grout, col, bevel=0.0)
        # Lush lawn strip along back facade
        _box("LawnStrip", (22.0, 4.5, 0.08), (0.0, 6.2, 0.0), m_grass, col, bevel=0.02)

        # Bright sky backdrop far behind school facade
        m_sky = make_emissive_material("Mat_CourtSky", "#AED9FF", strength=1.08)
        _plane_uv("SkyWall", 32.0, 14.0, (0.0, 14.5, 6.2), m_sky, col)

        # School building facade with crisp windows, awning & warm sunlit walls
        m_facade = make_soft_env_material("Mat_SchoolWall", "#F6E9D5", roughness=0.92, emission_boost=0.08)
        m_trim = make_soft_env_material("Mat_SchoolTrim", "#DFCBB0", roughness=0.90)
        m_awning = make_soft_env_material("Mat_Awning", "#2A6B52", roughness=0.86)
        m_win_gl = make_emissive_material("Mat_SchoolWin", "#8CC7EC", strength=0.82)
        m_win_fr = make_soft_env_material("Mat_SchoolWinFr", "#FFFBF4", roughness=0.88)

        _box("SchoolFacade", (20.0, 1.2, 6.4), (0.0, 8.8, 3.2), m_facade, col, bevel=0.02)
        _box("SchoolBase", (20.0, 1.32, 0.68), (0.0, 8.76, 0.34), m_trim, col, bevel=0.02)
        _box("SchoolRoofLip", (20.4, 1.65, 0.32), (0.0, 8.55, 6.35), m_trim, col, bevel=0.02)
        _box("SchoolAwning", (8.2, 1.55, 0.22), (0.0, 7.65, 2.75), m_awning, col, bevel=0.03, rot_deg=(12.0, 0.0, 0.0))

        for wx in (-5.6, -2.8, 0.0, 2.8, 5.6):
            for wz in (1.75, 4.35):
                _box(f"WinFr_{wx}_{wz}", (1.58, 0.14, 1.36), (wx, 8.16, wz), m_win_fr, col, bevel=0.02)
                _box(f"WinGl_{wx}_{wz}", (1.36, 0.16, 1.14), (wx, 8.15, wz), m_win_gl, col, bevel=0.01)
                _box(f"WinMullV_{wx}_{wz}", (0.06, 0.18, 1.16), (wx, 8.14, wz), m_win_fr, col, bevel=0.0)
                _box(f"WinMullH_{wx}_{wz}", (1.38, 0.18, 0.06), (wx, 8.14, wz), m_win_fr, col, bevel=0.0)

        # Stylized rounded courtyard trees (rich layered canopy greens catching sunlight)
        m_trunk = make_soft_env_material("Mat_TreeTrunk", "#7A5438", roughness=0.92)
        m_leaf_a = make_soft_env_material("Mat_LeafA", "#4F9F58", roughness=0.88)
        m_leaf_b = make_soft_env_material("Mat_LeafB", "#73C06A", roughness=0.88)
        tree_spots = [(-4.8, 5.4, 1.12), (4.6, 5.6, 1.05), (-2.2, 6.4, 0.88), (2.9, 6.5, 0.92)]
        for ti, (tx, ty, ts) in enumerate(tree_spots):
            _cyl(f"Trunk_{ti}", 0.20 * ts, 1.85 * ts, (tx, ty, 0.92 * ts), m_trunk, col, segs=12)
            _sphere(f"CanopyA_{ti}", 1.12 * ts, (1.12, 0.95, 0.92), (tx, ty, 2.38 * ts), m_leaf_a, col, 18, 14)
            _sphere(f"CanopyB_{ti}", 0.82 * ts, (1.05, 0.92, 0.86), (tx + 0.42 * ts, ty - 0.18 * ts, 2.85 * ts), m_leaf_b, col, 16, 12)
            _sphere(f"CanopyC_{ti}", 0.68 * ts, (1.08, 0.92, 0.85), (tx - 0.48 * ts, ty - 0.12 * ts, 2.18 * ts), m_leaf_b, col, 16, 12)

        # Courtyard outdoor lunch table + benches (Kei sits on back bench facing camera -Y!)
        m_wood = make_soft_env_material("Mat_TableWood", "#D49B63", roughness=0.86)
        m_leg = make_soft_env_material("Mat_TableMetal", "#475569", roughness=0.65)
        # Table top at Z = 0.72m, centered at (0.0, 0.0)
        _box("LunchTableTop", (1.85, 0.92, 0.065), (0.0, -0.58, 0.72), m_wood, col, bevel=0.02)
        for lx in (-0.72, 0.72):
            _box(f"TableLeg_{lx}", (0.075, 0.78, 0.70), (lx, -0.58, 0.35), m_leg, col, bevel=0.01)
            _box(f"BenchLeg_{lx}", (0.065, 0.32, 0.40), (lx, 0.06, 0.20), m_leg, col, bevel=0.01)
        _box("LunchBenchBack", (1.82, 0.36, 0.055), (0.0, 0.06, 0.42), m_wood, col, bevel=0.018)

        # Hero table props (subtle outline so they read crisply!)
        m_nb = make_toon_material("Mat_Notebook", "#E8EDF5", "#C4CEE0", rim_strength=0.10)
        m_nb_cov = make_toon_material("Mat_NbCover", "#26547C", "#183752", rim_strength=0.14)
        _box("Notebook", (0.28, 0.36, 0.026), (0.06, -0.50, 0.766), m_nb, col, out_mat=m_hero_out, bevel=0.006, rot_deg=(0, 0, 8), thickness=0.004)
        _box("NotebookSpine", (0.028, 0.362, 0.030), (-0.075, -0.52, 0.766), m_nb_cov, col, bevel=0.004, rot_deg=(0, 0, 8))

        # Movable rival cup + folded napkin (repositioned cleanly per shot in render_shot.py!)
        m_cup = make_toon_material("Mat_RivalCup", "#F4EFE6", "#CFC6B8", rim_strength=0.16)
        m_cup_lid = make_toon_material("Mat_CupLid", "#D9383A", "#9E2224", rim_strength=0.18)
        m_tray = make_toon_material("Mat_Tray", "#3E4A59", "#28313D", rim_strength=0.10)
        cup_piv = bpy.data.objects.new("RivalCup_Pivot", None)
        cup_piv.location = (0.48, -0.58, 0.755)
        col.objects.link(cup_piv)
        cup_b = _cyl("RivalCupBody", 0.048, 0.135, (0.0, 0.0, 0.068), m_cup, col, out_mat=m_hero_out, segs=18, thickness=0.0045)
        cup_b.parent = cup_piv
        cup_l = _cyl("RivalCupLid", 0.052, 0.018, (0.0, 0.0, 0.142), m_cup_lid, col, out_mat=m_hero_out, segs=18, thickness=0.0035)
        cup_l.parent = cup_piv
        tray = _box("DevonTray", (0.34, 0.24, 0.018), (0.0, 0.0, 0.009), m_tray, col, out_mat=m_hero_out, bevel=0.006, thickness=0.0035)
        tray.parent = cup_piv

        m_napkin = make_toon_material("Mat_Napkin", "#FFFDF9", "#E2D9CE", rim_strength=0.12)
        nap_piv = bpy.data.objects.new("Napkin_Pivot", None)
        nap_piv.location = (-0.28, -0.56, 0.764)
        col.objects.link(nap_piv)
        nap = _box("FoldedNapkin", (0.14, 0.12, 0.014), (0.0, 0.0, 0.0), m_napkin, col, out_mat=m_hero_out, bevel=0.004, rot_deg=(0, 0, -14), thickness=0.003)
        nap.parent = nap_piv

        # Warm diagonal sunlight shaft accents for theatrical TOI look
        _add_sunbeam_shaft("CourtBeam1", (-1.8, 1.4, 2.5), (1.8, 4.8), col, "#FFF4C8", alpha=0.06, rot_deg=(12.0, -24.0, 0.0))
        _add_sunbeam_shaft("CourtBeam2", (2.1, 2.1, 2.6), (1.6, 4.8), col, "#FFF4C8", alpha=0.05, rot_deg=(12.0, -24.0, 0.0))

    return col
