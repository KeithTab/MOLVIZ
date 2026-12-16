"""Blender color conversion and molecular material setup."""

import bpy


def rgb(hex_code):
    def linear(byte):
        value = int(byte, 16) / 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    return tuple(linear(hex_code[i : i + 2]) for i in (1, 3, 5)) + (1,)


def material(name, color, gradient=False):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = rgb(color)
    mat.use_nodes = True
    tree = mat.node_tree
    shader = tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = mat.diffuse_color
    shader.inputs["Roughness"].default_value = 0.34
    if gradient:
        facing = tree.nodes.new("ShaderNodeLayerWeight")
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = mat.diffuse_color
        ramp.color_ramp.elements[1].color = tuple(
            0.55 * v + 0.08 for v in mat.diffuse_color[:3]
        ) + (1,)
        tree.links.new(facing.outputs["Facing"], ramp.inputs[0])
        tree.links.new(ramp.outputs[0], shader.inputs["Base Color"])
    return mat
