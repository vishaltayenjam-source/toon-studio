"""Linear-space cel shader and outline helpers for TOI-style Blender 5.2 LTS EEVEE."""

import bpy


def hex_to_linear_rgba(hex_str, alpha=1.0):
    """Convert sRGB hex color (#RRGGBB) to Blender linear RGBA."""
    h = hex_str.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        lin = c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        out.append(lin)
    return (out[0], out[1], out[2], alpha)


def shade_hex(hex_str, factor=0.72, cool_shift=(0.0, 0.0, 0.04)):
    """Create a harmonious cel-shadow hex color from a base sRGB hex."""
    h = hex_str.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    sr = max(0.0, min(1.0, rgb[0] * factor + cool_shift[0]))
    sg = max(0.0, min(1.0, rgb[1] * factor + cool_shift[1]))
    sb = max(0.0, min(1.0, rgb[2] * factor + cool_shift[2]))
    return "#{:02X}{:02X}{:02X}".format(int(sr * 255), int(sg * 255), int(sb * 255))


DEFAULT_INK_HEX = "#2B1B3D"


def make_outline_material(name="Mat_Outline", ink_hex=DEFAULT_INK_HEX):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = hex_to_linear_rgba(ink_hex)
    emit.inputs["Strength"].default_value = 1.0
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_toon_material(
    name,
    base_hex,
    shadow_hex=None,
    rim_strength=0.14,
    shadow_pos=0.38,
    rim_pos=0.74,
    rim_hex="#FFF1DC",
):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    if shadow_hex is None:
        shadow_hex = shade_hex(base_hex, factor=0.72, cool_shift=(-0.01, -0.01, 0.04))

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
    ramp.color_ramp.elements[0].color = hex_to_linear_rgba(shadow_hex)
    ramp.color_ramp.elements[1].position = shadow_pos
    ramp.color_ramp.elements[1].color = hex_to_linear_rgba(base_hex)

    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Strength"].default_value = 1.0

    nt.links.new(diff.outputs["BSDF"], s2rgb.inputs["Shader"])
    nt.links.new(s2rgb.outputs["Color"], ramp.inputs["Fac"])

    if rim_strength > 0.0:
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.25
        rim_ramp = nt.nodes.new("ShaderNodeValToRGB")
        rim_ramp.color_ramp.interpolation = "CONSTANT"
        rim_ramp.color_ramp.elements[0].position = 0.0
        rim_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        rim_ramp.color_ramp.elements[1].position = rim_pos
        rim_ramp.color_ramp.elements[1].color = (rim_strength, rim_strength, rim_strength, 1.0)

        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "ADD"
        mix.clamp_result = True
        mix.inputs["B"].default_value = hex_to_linear_rgba(rim_hex)

        nt.links.new(lw.outputs["Facing"], rim_ramp.inputs["Fac"])
        nt.links.new(rim_ramp.outputs["Color"], mix.inputs["Factor"])
        nt.links.new(ramp.outputs["Color"], mix.inputs["A"])
        nt.links.new(mix.outputs["Result"], emit.inputs["Color"])
    else:
        nt.links.new(ramp.outputs["Color"], emit.inputs["Color"])

    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_emissive_material(name, color_hex, strength=1.2):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = hex_to_linear_rgba(color_hex)
    emit.inputs["Strength"].default_value = strength
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_matte_floor_material(name, color_hex="#EFE6DE"):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba(color_hex)
        bsdf.inputs["Roughness"].default_value = 1.0
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.0
    return mat


def make_face_material(name, face_png_path):
    """Transparent RGBA emission decal material for crisp unshaded cartoon expressions."""
    if name in bpy.data.materials:
        mat = bpy.data.materials[name]
    else:
        mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    if hasattr(mat, "blend_method"):
        try:
            mat.blend_method = "CLIP"
        except Exception:
            pass
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.name = "FaceTextureNode"
    tex.extension = "CLIP"
    if face_png_path:
        img = bpy.data.images.load(str(face_png_path), check_existing=True)
        img.alpha_mode = "STRAIGHT"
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


def apply_style(obj, mat, outline_mat=None, thickness=0.007, smooth=True):
    """Assign base toon material + inverted-hull Solidify outline (zero Freestyle/LineArt)."""
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    if outline_mat is not None and thickness > 0.0:
        obj.data.materials.append(outline_mat)
        mod = obj.modifiers.new(name="ToonOutline", type="SOLIDIFY")
        mod.thickness = thickness
        mod.offset = 1.0
        mod.use_flip_normals = True
        mod.material_offset = 1
        mod.use_quality_normals = True
    if smooth and obj.type == "MESH":
        for poly in obj.data.polygons:
            poly.use_smooth = True


def configure_eevee_standard(scene, res_x=960, res_y=540, fps=12, samples=2):
    """Configure Blender 5.2 LTS EEVEE with Standard color management and no CPU ray tracing."""
    available = {item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items}
    if "BLENDER_EEVEE" in available:
        scene.render.engine = "BLENDER_EEVEE"
    elif "BLENDER_EEVEE_NEXT" in available:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    else:
        scene.render.engine = "BLENDER_EEVEE"

    if hasattr(scene.eevee, "use_raytracing"):
        scene.eevee.use_raytracing = False
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = samples
    if hasattr(scene.eevee, "use_shadows"):
        scene.eevee.use_shadows = True

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"

    # Prevent AgX/Filmic highlight blowout on toon flat colors
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
