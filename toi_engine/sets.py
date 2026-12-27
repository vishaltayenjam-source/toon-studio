"""Modular low-poly toon sets (bedroom, kitchen, school_gym, city_bridge) with warm lighting."""

import math
import bpy
import bmesh
from mathutils import Euler

from toi_engine.shader import (
    apply_style,
    hex_to_linear_rgba,
    make_emissive_material,
    make_matte_floor_material,
    make_outline_material,
    make_toon_material,
)


def _box(name, size_xyz, loc, mat, out_mat, col, bevel=0.02, rot_deg=(0.0, 0.0, 0.0), thickness=0.008):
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
    apply_style(obj, mat, out_mat, thickness=thickness, smooth=False)
    return obj


def _cyl(name, radius, depth, loc, mat, out_mat, col, segs=20, rot_deg=(0.0, 0.0, 0.0), thickness=0.007):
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


def _add_cracks(name, center, radius, col, ink_mat, z_height=0.025):
    """Stylized crisp comic floor cracks lying cleanly above rug/floor surfaces."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rays = 10
    for i in range(rays):
        ang = (2.0 * math.pi * i) / rays + (i % 3) * 0.14
        r_len = radius * (0.68 + 0.32 * ((i * 7) % 5) / 4.0)
        w = 0.028
        nx, ny = -math.sin(ang) * w, math.cos(ang) * w
        dx, dy = math.cos(ang) * r_len, math.sin(ang) * r_len
        v0 = bm.verts.new((center[0] + nx, center[1] + ny, z_height))
        v1 = bm.verts.new((center[0] - nx, center[1] - ny, z_height))
        v2 = bm.verts.new((center[0] + dx - nx * 0.2, center[1] + dy - ny * 0.2, z_height))
        v3 = bm.verts.new((center[0] + dx + nx * 0.2, center[1] + dy + ny * 0.2, z_height))
        bm.faces.new((v0, v1, v2, v3))
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    apply_style(obj, ink_mat, None, thickness=0.0, smooth=False)
    return obj


def setup_world_lighting(scene, bg_hex="#F2E8DE", bg_strength=0.62, sun_energy=2.1, sun_rot=(42.0, 14.0, -28.0), sun_hex="#FFF4E0"):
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
        sun_data.angle = math.radians(3.5)
    sun_obj = bpy.data.objects.new(name="KeySun", object_data=sun_data)
    scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = Euler([math.radians(a) for a in sun_rot], "XYZ")
    return sun_obj


def build_set(set_name, scene, cracked=False, night=False, fridge_lifted=False):
    """Build one of the 4 modular sets: bedroom, kitchen, school_gym, city_bridge."""
    col = bpy.data.collections.new(f"Set_{set_name}")
    scene.collection.children.link(col)
    m_out = make_outline_material("Mat_SetOutline", "#2B1B3D")
    m_ink = make_emissive_material("Mat_CrackInk", "#2B1B3D", strength=0.35)

    if set_name == "bedroom":
        if night:
            setup_world_lighting(scene, bg_hex="#2D3556", bg_strength=0.60, sun_energy=1.55, sun_rot=(46.0, -12.0, -28.0), sun_hex="#B4C6FF")
            # Warm bedside lamp fill so midnight faces glow tenderly
            lamp_data = bpy.data.lights.new("NightLamp", type="POINT")
            lamp_data.energy = 85.0
            lamp_data.color = hex_to_linear_rgba("#FFD599")[:3]
            lamp_obj = bpy.data.objects.new("NightLamp", lamp_data)
            lamp_obj.location = (-0.55, 0.35, 1.35)
            scene.collection.objects.link(lamp_obj)
        else:
            setup_world_lighting(scene, bg_hex="#F7EBD8", bg_strength=0.68, sun_energy=2.2, sun_rot=(42.0, 12.0, -32.0), sun_hex="#FFF1D6")

        floor_mat = make_matte_floor_material("Mat_WoodFloor", "#A57F61" if night else "#D7B28B")
        _box("Floor", (12.0, 10.0, 0.2), (0.0, 1.0, -0.1), floor_mat, None, col, bevel=0.0, thickness=0.0)
        wall_mat = make_toon_material("Mat_BedWall", "#4A527A" if night else "#F5E4CF", "#333A5A" if night else "#E1C7AB", 0.04)
        _box("BackWall", (12.0, 0.25, 5.2), (0.0, 2.35, 2.6), wall_mat, m_out, col, bevel=0.0)
        _box("SideWallL", (0.25, 9.0, 5.2), (-4.0, 0.0, 2.6), wall_mat, m_out, col, bevel=0.0)
        _box("SideWallR", (0.25, 9.0, 5.2), (4.0, 0.0, 2.6), wall_mat, m_out, col, bevel=0.0)

        m_trim = make_toon_material("Mat_Baseboard", "#D9A973" if not night else "#5B607D", rim_strength=0.05)
        _box("Baseboard", (11.8, 0.08, 0.20), (0.0, 2.19, 0.10), m_trim, m_out, col, bevel=0.01)

        win_frame = make_toon_material("Mat_WinFrame", "#8E6342", "#65442A", 0.08)
        win_glow = make_emissive_material("Mat_WinGlow", "#263661" if night else "#FFE28A", strength=1.1 if night else 1.45)
        _box("WindowFrame", (1.85, 0.14, 1.55), (0.95, 2.20, 1.78), win_frame, m_out, col, bevel=0.03)
        _box("WindowGlass", (1.58, 0.08, 1.28), (0.95, 2.16, 1.78), win_glow, None, col, bevel=0.0, thickness=0.0)
        _box("WinMullionV", (0.06, 0.12, 1.32), (0.95, 2.14, 1.78), win_frame, m_out, col, bevel=0.01, thickness=0.004)
        _box("WinMullionH", (1.60, 0.12, 0.06), (0.95, 2.14, 1.78), win_frame, m_out, col, bevel=0.01, thickness=0.004)

        m_bed = make_toon_material("Mat_BedFrame", "#8F6240", rim_strength=0.08)
        m_blanket = make_toon_material("Mat_Blanket", "#64BCB5", "#438E8D", 0.12)
        m_pillow = make_toon_material("Mat_Pillow", "#F7F3EE", "#D5CCC2", 0.08)
        _box("BedFrame", (1.65, 2.10, 0.38), (-1.85, 1.15, 0.19), m_bed, m_out, col, bevel=0.04)
        _box("Headboard", (1.72, 0.14, 1.05), (-1.85, 2.10, 0.52), m_bed, m_out, col, bevel=0.04)
        _box("Mattress", (1.55, 1.98, 0.24), (-1.85, 1.15, 0.48), m_blanket, m_out, col, bevel=0.07)
        _box("Pillow", (0.85, 0.42, 0.16), (-1.85, 1.82, 0.66), m_pillow, m_out, col, bevel=0.06)

        _box("Nightstand", (0.58, 0.48, 0.55), (-0.72, 1.85, 0.275), m_bed, m_out, col, bevel=0.03)
        m_clock = make_toon_material("Mat_ClockBody", "#34394A", rim_strength=0.14)
        m_digits = make_emissive_material("Mat_ClockGlow", "#FF6B5A" if not night else "#7DD3FC", strength=1.4)
        _box("AlarmClock", (0.28, 0.16, 0.16), (-0.72, 1.85, 0.63), m_clock, m_out, col, bevel=0.025)
        _box("ClockFace", (0.22, 0.03, 0.10), (-0.72, 1.76, 0.63), m_digits, None, col, bevel=0.0, thickness=0.0)

        m_rug = make_toon_material("Mat_Rug", "#E6B8A2" if not night else "#576285", rim_strength=0.02)
        _box("Rug", (2.4, 1.65, 0.02), (0.0, 0.05, 0.01), m_rug, m_out, col, bevel=0.01, thickness=0.004)

        if cracked:
            _add_cracks("FloorCracks", (0.0, 0.0), 1.15, col, m_ink)

    elif set_name == "kitchen":
        setup_world_lighting(scene, bg_hex="#F7EDE0", bg_strength=0.68, sun_energy=2.1, sun_rot=(40.0, 16.0, -30.0))
        floor_mat = make_matte_floor_material("Mat_KitchenFloor", "#EDE2D4")
        _box("Floor", (12.0, 10.0, 0.2), (0.0, 1.0, -0.1), floor_mat, None, col, bevel=0.0, thickness=0.0)
        m_tile = make_toon_material("Mat_TileAlt", "#DFCFBD", "#CBB7A1", 0.02)
        for ix in range(-4, 5):
            for iy in range(-2, 3):
                if (ix + iy) % 2 == 0:
                    _box(f"Tile_{ix}_{iy}", (0.85, 0.85, 0.012), (ix * 0.88, iy * 0.88, 0.004), m_tile, None, col, bevel=0.0, thickness=0.0)

        m_wall = make_toon_material("Mat_KitWall", "#F8EFE2", "#E2D1BC", 0.03)
        _box("BackWall", (12.0, 0.25, 5.2), (0.0, 2.35, 2.6), m_wall, m_out, col, bevel=0.0)

        m_cab = make_toon_material("Mat_Cabinet", "#88BDB7", "#5D8E8C", 0.10)
        m_top = make_toon_material("Mat_CounterTop", "#F2ECE4", "#D2C8BC", 0.08)
        _box("Counter", (3.6, 0.72, 0.88), (-0.8, 1.85, 0.44), m_cab, m_out, col, bevel=0.025)
        _box("CounterTop", (3.72, 0.78, 0.08), (-0.8, 1.85, 0.92), m_top, m_out, col, bevel=0.02)

        m_fridge = make_toon_material("Mat_Fridge", "#F5E7CE", "#D7C3A1", 0.16)
        m_handle = make_toon_material("Mat_Metal", "#B8C0CC", "#7C8696", 0.24)
        fr_pivot = bpy.data.objects.new("Fridge_Pivot", None)
        fr_pivot.location = (1.78, 1.68, 0.30 if fridge_lifted else 0.0)
        fr_pivot.rotation_euler = Euler((0.0, math.radians(10.0 if fridge_lifted else 0.0), 0.0), "XYZ")
        col.objects.link(fr_pivot)
        fb = _box("FridgeBody", (0.96, 0.82, 1.92), (0.0, 0.0, 0.96), m_fridge, m_out, col, bevel=0.06)
        fb.parent = fr_pivot
        fd = _box("FridgeDivider", (0.98, 0.06, 0.04), (0.0, -0.40, 1.32), m_handle, m_out, col, bevel=0.01, thickness=0.004)
        fd.parent = fr_pivot
        fh = _box("FridgeHandle", (0.05, 0.08, 0.42), (-0.36, -0.44, 1.02), m_handle, m_out, col, bevel=0.015)
        fh.parent = fr_pivot

        m_terra = make_toon_material("Mat_Terracotta", "#C9754D", "#8E4B2E", 0.12)
        m_leaf = make_toon_material("Mat_OliveLeaf", "#679B68", "#436E45", 0.12)
        _cyl("OlivePot", 0.22, 0.36, (-0.95, 1.75, 1.14), m_terra, m_out, col, segs=18)
        _cyl("OliveTree", 0.28, 0.45, (-0.95, 1.75, 1.56), m_leaf, m_out, col, segs=12)

        if cracked:
            _add_cracks("KitchenCracks", (0.2, 0.1), 0.78, col, m_ink)

    elif set_name == "school_gym":
        setup_world_lighting(scene, bg_hex="#F4EFE6", bg_strength=0.68, sun_energy=2.1, sun_rot=(38.0, -18.0, 26.0))
        floor_mat = make_matte_floor_material("Mat_GymFloor", "#DEB581")
        _box("Floor", (18.0, 14.0, 0.2), (0.0, 2.0, -0.1), floor_mat, None, col, bevel=0.0, thickness=0.0)
        m_stripe = make_toon_material("Mat_LaneStripe", "#E05252", "#A83535", 0.04)
        _box("LaneStripe1", (14.0, 0.12, 0.015), (0.0, -0.45, 0.006), m_stripe, None, col, bevel=0.0, thickness=0.0)
        _box("LaneStripe2", (14.0, 0.12, 0.015), (0.0, 0.55, 0.006), m_stripe, None, col, bevel=0.0, thickness=0.0)

        m_wall = make_toon_material("Mat_GymWall", "#EFE6DC", "#D4C8BC", 0.04)
        _box("BackWall", (18.0, 0.3, 6.2), (0.0, 3.8, 3.1), m_wall, m_out, col, bevel=0.0)

        m_locker = make_toon_material("Mat_Locker", "#5E7C9E", "#3E5673", 0.12)
        for i in range(6):
            lx = -2.4 + i * 0.58
            _box(f"Locker_{i}", (0.54, 0.48, 1.98), (lx, 3.35, 0.99), m_locker, m_out, col, bevel=0.02, thickness=0.006)

        m_bleach = make_toon_material("Mat_Bleacher", "#A6896B", "#7A6047", 0.08)
        for step in range(3):
            _box(f"Bleacher_{step}", (2.8, 0.55, 0.35 + step * 0.32), (2.7, 2.5 + step * 0.52, (0.35 + step * 0.32) * 0.5), m_bleach, m_out, col, bevel=0.02)

        m_sled = make_toon_material("Mat_Sled", "#454D5E", "#2A303D", 0.22)
        m_warn = make_toon_material("Mat_SledWarn", "#FBBF24", "#C28E12", 0.18)
        _box("IronSledBase", (0.85, 0.72, 0.24), (1.35, 0.0, 0.12), m_sled, m_out, col, bevel=0.03)
        _box("IronSledPlate", (0.68, 0.56, 0.30), (1.35, 0.0, 0.38), m_sled, m_out, col, bevel=0.03)
        _box("IronSledStripe", (0.72, 0.58, 0.07), (1.35, 0.0, 0.24), m_warn, m_out, col, bevel=0.01)

    elif set_name == "city_bridge":
        setup_world_lighting(scene, bg_hex="#CBD5E1", bg_strength=0.65, sun_energy=1.9, sun_rot=(48.0, 18.0, -34.0), sun_hex="#E2E8F0")
        m_road = make_matte_floor_material("Mat_Asphalt", "#4A5263")
        _box("BridgeRoad", (18.0, 9.0, 0.35), (0.0, 0.0, -0.175), m_road, None, col, bevel=0.0, thickness=0.0)

        m_rail = make_toon_material("Mat_GuardRail", "#EAB308", "#B48306", 0.16)
        m_post = make_toon_material("Mat_Post", "#64748B", "#404B5C", 0.12)
        for px in (-4.0, -2.5, -1.0, 3.0, 4.5):
            _box(f"RailPost_{px}", (0.14, 0.14, 0.95), (px, 2.8, 0.475), m_post, m_out, col, bevel=0.015)
        _box("GuardRailL", (4.5, 0.12, 0.22), (-2.6, 2.8, 0.82), m_rail, m_out, col, bevel=0.015)
        _box("GuardRailR", (2.6, 0.12, 0.22), (3.8, 2.8, 0.82), m_rail, m_out, col, bevel=0.015)

        m_city1 = make_toon_material("Mat_City1", "#94A3B8", "#748399", 0.0)
        m_city2 = make_toon_material("Mat_City2", "#A8B7C9", "#8999AD", 0.0)
        for idx, (cx, cy, cw, ch) in enumerate([
            (-6.5, 16.0, 2.4, 7.5), (-3.8, 17.5, 2.8, 10.5), (-0.8, 18.0, 2.2, 6.2),
            (2.2, 16.8, 3.1, 9.2), (5.6, 17.2, 2.5, 7.8), (8.2, 18.2, 2.6, 5.5),
        ]):
            _box(f"CityBldg_{idx}", (cw, 2.0, ch), (cx, cy, ch * 0.5 - 3.5), m_city1 if idx % 2 == 0 else m_city2, None, col, bevel=0.0, thickness=0.0)

        # Side-profile yellow school bus angled dramatically across bridge edge!
        m_bus = make_toon_material("Mat_BusYellow", "#FACC15", "#CA9A0A", 0.18)
        m_bus_win = make_toon_material("Mat_BusGlass", "#334155", "#1E293B", 0.22)
        m_tire = make_toon_material("Mat_Tire", "#1F2937", "#111827", 0.08)
        m_stripe = make_toon_material("Mat_BusStripe", "#1E293B", "#0F172A", 0.08)
        m_head = make_emissive_material("Mat_Headlight", "#FEF9C3", strength=1.5)
        bus_empty = bpy.data.objects.new("SchoolBus_Pivot", None)
        bus_empty.location = (2.15, 2.15, 0.72)
        bus_empty.rotation_euler = Euler((math.radians(6.0), math.radians(-18.0), math.radians(-78.0)), "XYZ")
        col.objects.link(bus_empty)

        bus_body = _box("BusBody", (1.82, 4.35, 1.72), (0.0, 0.0, 0.55), m_bus, m_out, col, bevel=0.14, thickness=0.012)
        bus_body.parent = bus_empty
        bus_stripe = _box("BusStripe", (1.88, 4.25, 0.16), (0.0, 0.0, 0.35), m_stripe, m_out, col, bevel=0.02, thickness=0.006)
        bus_stripe.parent = bus_empty
        for wy in (-1.2, -0.4, 0.4, 1.2):
            bw = _box(f"BusWin_{wy}", (1.88, 0.62, 0.56), (0.0, wy, 0.88), m_bus_win, m_out, col, bevel=0.03, thickness=0.006)
            bw.parent = bus_empty
        for hx in (-0.58, 0.58):
            hl = _cyl(f"Headlight_{hx}", 0.13, 0.08, (hx, -2.18, 0.25), m_head, m_out, col, segs=12, rot_deg=(90.0, 0.0, 0.0), thickness=0.005)
            hl.parent = bus_empty
        for wx in (-0.88, 0.88):
            for wy in (-1.35, 1.25):
                wh = _cyl(f"BusWheel_{wx}_{wy}", 0.38, 0.24, (wx, wy, -0.26), m_tire, m_out, col, segs=18, rot_deg=(0.0, 90.0, 0.0), thickness=0.008)
                wh.parent = bus_empty

        # Taut steel tow-cable from bus front to Leo's hands
        m_cable = make_toon_material("Mat_Cable", "#334155", "#1E293B", 0.14)
        _cyl("TowCable", 0.028, 2.35, (0.65, 0.72, 0.88), m_cable, m_out, col, segs=10, rot_deg=(88.0, 0.0, -56.0), thickness=0.004)

        if cracked:
            _add_cracks("BridgeCrater", (-0.25, -0.15), 1.45, col, m_ink)

    return col
