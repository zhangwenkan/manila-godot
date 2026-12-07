"""Author restrained wood surfaces inside the verified GUI Blender MCP session."""

from pathlib import Path

import bpy
import numpy as np


def _packed_image(name, rgb, output_directory, color_space):
    """Save literal channel values, then pack a freshly decoded PNG datablock."""
    height, width = rgb.shape[:2]
    rgba = np.ones((height, width, 4), dtype=np.float32)
    rgba[:, :, :3] = rgb
    temporary = bpy.data.images.new(name + " write", width, height, alpha=False)
    temporary.colorspace_settings.name = "Non-Color"
    temporary.pixels.foreach_set(rgba.ravel())
    path = output_directory / (name + ".png")
    temporary.filepath_raw = str(path)
    temporary.file_format = "PNG"
    temporary.save()
    image = bpy.data.images.load(str(path), check_existing=False)
    image.name = name
    image.colorspace_settings.name = color_space
    image.pack()
    bpy.data.images.remove(temporary)
    return image


def _wood_fields(key, seed, size):
    """U follows the length of the timber. V crosses its growth bands."""
    v, u = np.mgrid[0:size, 0:size].astype(np.float32) / size
    rng = np.random.default_rng(seed)
    phase = float(rng.uniform(0, np.pi * 2))
    bend = .023 * np.sin(u * 5.4 + phase) + .008 * np.sin(u * 12.5 + phase)
    grain = v + bend
    broad = np.sin(grain * 24 + .35 * np.sin(u * 4.6 + phase))
    latewood = np.maximum(0, np.cos(grain * 37 + phase)) ** 10
    cloud = np.sin(u * 7.1 + phase) * np.sin(v * 8.3 - phase)
    split = np.zeros_like(u)
    pores = np.zeros_like(u)
    # Long fibres are sparse and interrupted. Each board can use an offset UV.
    for index in range(7):
        center = float(rng.uniform(.05, .95))
        start = float(rng.uniform(.02, .72))
        length = float(rng.uniform(.13, .28))
        path = center + .006 * np.sin(u * 10 + phase + index)
        span = np.exp(-((u - start - length * .5) / (length * .48)) ** 6)
        pores += np.exp(-((v - path) / .0027) ** 2) * span
    for index in range(2):
        center = float(rng.uniform(.12, .88))
        start = .03 if index == 0 else .68
        span = np.exp(-((u - start) / .16) ** 4)
        path = center + .009 * np.sin(u * 8 + index + phase)
        split += np.exp(-((v - path) / .0035) ** 2) * span

    if key == "endgrain":
        radius = np.sqrt(((u - .27) * .8) ** 2 + ((v - .65) * 1.1) ** 2)
        broad = np.sin(radius * 32)
        latewood = np.maximum(0, np.cos(radius * 43)) ** 8
        pores *= .2
        split *= .4

    contrast = .82 if key.startswith("floor") else 1.0
    pigment = 1 + contrast * (.032 * broad - .023 * latewood + .014 * cloud)
    pigment -= .075 * split + .020 * pores
    # Roughness follows broad cut/worn wood and its open fibres independently
    # of the pigment, without painted highlights or baked contact shadows.
    roughness = np.clip(.78 + .025 * cloud + .025 * latewood + .04 * split
                        + .025 * pores - .030 * np.maximum(broad, 0), .70, .88)
    height = .000055 * broad - .000035 * latewood - .000065 * pores - .00010 * split
    long_span, cross_span = (2.3, .27) if key.startswith("floor") else (1.6, .35)
    if key == "endgrain":
        long_span, cross_span = .30, .30
    dv, du = np.gradient(height, cross_span / size, long_span / size)
    normal = np.stack((-du, -dv, np.ones_like(u)), axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    return pigment, roughness, normal * .5 + .5


def apply_wood_surfaces(materials, output_directory):
    """Attach packed glTF-compatible color, roughness and tangent-normal maps.

    The caller supplies linear base colors on ``material.diffuse_color`` and
    meshes whose UVMap has its U axis along the timber. Return export evidence.
    """
    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    keys = ("floor", "floor_light", "floor_dark", "wood", "wood_light",
            "timber", "stave", "stave_light", "endgrain")
    report = {}
    for index, key in enumerate(keys):
        material = materials[key]
        material.use_nodes = True
        nodes = material.node_tree.nodes
        links = material.node_tree.links
        shader = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
        for node in list(nodes):
            if node.type in {"TEX_IMAGE", "NORMAL_MAP", "BUMP"}:
                nodes.remove(node)
        pigment, roughness, normals = _wood_fields(key, 271 + index * 11, 512)
        base = np.array(material.diffuse_color[:3], dtype=np.float32)
        base_srgb = np.where(base <= .0031308, base * 12.92,
                             1.055 * base ** (1 / 2.4) - .055)
        albedo = np.clip(base_srgb * pigment[:, :, None], 0, 1)
        color_image = _packed_image("DeckWeight_" + key + "_Color", albedo,
                                    output_directory, "sRGB")
        roughness_rgb = np.repeat(roughness[:, :, None], 3, axis=2)
        rough_image = _packed_image("DeckWeight_" + key + "_Roughness", roughness_rgb,
                                    output_directory, "Non-Color")
        normal_image = _packed_image("DeckWeight_" + key + "_Normal", normals,
                                     output_directory, "Non-Color")
        color_node = nodes.new("ShaderNodeTexImage")
        color_node.image = color_image
        rough_node = nodes.new("ShaderNodeTexImage")
        rough_node.image = rough_image
        normal_node = nodes.new("ShaderNodeTexImage")
        normal_node.image = normal_image
        for node in (color_node, rough_node, normal_node):
            node.interpolation = "Linear"
            node.extension = "REPEAT"
        normal_map = nodes.new("ShaderNodeNormalMap")
        normal_map.space = "TANGENT"
        normal_map.uv_map = "UVMap"
        normal_map.inputs["Strength"].default_value = 1.0
        shader.inputs["Base Color"].default_value = (1, 1, 1, 1)
        shader.inputs["Roughness"].default_value = 1.0
        shader.inputs["Specular IOR Level"].default_value = .23
        links.new(color_node.outputs["Color"], shader.inputs["Base Color"])
        links.new(rough_node.outputs["Color"], shader.inputs["Roughness"])
        links.new(normal_node.outputs["Color"], normal_map.inputs["Color"])
        links.new(normal_map.outputs["Normal"], shader.inputs["Normal"])
        angles = np.degrees(np.arccos(np.clip(normals[:, :, 2] * 2 - 1, -1, 1)))
        report[key] = {
            "images": [str(output_directory / (image.name.split(".")[0] + ".png"))
                       for image in (color_image, rough_image, normal_image)],
            "roughness_range": [float(roughness.min()), float(roughness.max())],
            "normal_angle_median_degrees": float(np.median(angles)),
            "normal_angle_95_percentile_degrees": float(np.percentile(angles, 95)),
            "normal_convention": "OpenGL tangent space, UVMap",
        }
    return report
