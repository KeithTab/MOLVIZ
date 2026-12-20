"""Camera-relative lights, measured display colors and source-based details for Blender."""

import bpy
from mathutils import Vector

from molecular import ROD_RADIUS, SINGLE_RADIUS, ball_sticks
from parts import single_chain, tag
from primitives import add_bonds, add_spheres


INK_PIGMENT = "MOLVIZ Pigment"


def linear_color(value):
    if not isinstance(value, str) or len(value) != 7 or value[0] != "#":
        raise ValueError("Use an sRGB color such as #438895.")

    def linear(v):
        x = v / 255
        return x / 12.92 if x <= .04045 else ((x + .055) / 1.055)**2.4

    return tuple(linear(v) for v in bytes.fromhex(value[1:])) + (1.,)


def studio_material(name, color, roughness=.38, grain=0., metal=0., coat=.12, fill=0., ink=False):
    """A tactile finish. All dimensions, including noise, use scene units."""
    if type(ink) is not bool:
        raise ValueError("Use ink=True or ink=False for illustrated edges.")
    if not all(0 <= v <= 1 for v in (roughness, grain, metal, coat, fill)):
        raise ValueError("Material parameters must be between 0 and 1.")
    mat = bpy.data.materials.new(name)
    if not mat.node_tree:
        mat.use_nodes = True
    mat.diffuse_color = linear_color(color)
    tree = mat.node_tree
    bsdf = tree.nodes.get("Principled BSDF")
    for socket, value in (("Base Color", mat.diffuse_color), ("Roughness", roughness),
                          ("Metallic", metal), ("Coat Weight", coat), ("Specular IOR Level", .32)):
        bsdf.inputs[socket].default_value = value
    if fill:
        bsdf.inputs["Emission Color"].default_value = mat.diffuse_color
        bsdf.inputs["Emission Strength"].default_value = fill
        mat["molviz_fill"] = True
    if grain > .001:
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.location = (-640, -300)
        coords = tree.nodes.new("ShaderNodeTexCoord")
        coords.location = (-850, -300)
        noise.inputs["Scale"].default_value = 4.
        noise.inputs["Detail"].default_value = 2.
        bump = tree.nodes.new("ShaderNodeBump")
        bump.location = (-365, -300)
        bump.inputs["Strength"].default_value = grain
        bump.inputs["Distance"].default_value = .065
        tree.links.new(coords.outputs["Object"], noise.inputs["Vector"])
        tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    if ink:
        _illustrate(mat)
    return mat


def _illustrate(mat):
    """Flatten the visible pigment and draw grazing edges, without lighting neighboring objects."""
    tree = mat.node_tree
    link = tree.links.new
    output = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
    surface = output.inputs["Surface"]
    base = surface.links[0].from_socket

    def node(kind, x, y):
        item = tree.nodes.new(kind)
        item.location = (x, y)
        return item

    # An angular ramp follows the surface at any object scale and output resolution.
    facing = node("ShaderNodeLayerWeight", 380, 670)
    facing.inputs["Blend"].default_value = .5
    ramp = node("ShaderNodeMapRange", 590, 670)
    ramp.interpolation_type = "SMOOTHSTEP"
    ramp.inputs["From Min"].default_value = .606
    ramp.inputs["From Max"].default_value = .775
    link(facing.outputs["Facing"], ramp.inputs["Value"])

    paint = node("ShaderNodeEmission", 380, -180)
    paint.name = INK_PIGMENT
    paint.inputs["Color"].default_value = mat.diffuse_color
    shade = node("ShaderNodeMixShader", 590, 140)
    shade.inputs[0].default_value = .62
    link(base, shade.inputs[1])
    link(paint.outputs[0], shade.inputs[2])
    pen = node("ShaderNodeEmission", 590, -130)
    pen.inputs["Color"].default_value = linear_color("#223142")
    edge = node("ShaderNodeMixShader", 810, 250)
    link(ramp.outputs["Result"], edge.inputs[0])
    link(shade.outputs[0], edge.inputs[1])
    link(pen.outputs[0], edge.inputs[2])

    visible = node("ShaderNodeLightPath", 810, 790)
    mix = node("ShaderNodeMixShader", 1040, 140)
    link(visible.outputs["Is Camera Ray"], mix.inputs[0])
    link(base, mix.inputs[1])
    link(edge.outputs[0], mix.inputs[2])
    output.location = (1450, 140)
    link(mix.outputs[0], surface)
    mat["molviz_ink"] = True


def studio_background(bottom, top=None, ambient=.38, variation=0.):
    """A camera-only gradient keeps the illustration background independent of scene lighting."""
    scene = bpy.context.scene
    if not scene.world:
        scene.world = bpy.data.worlds.new("MOLVIZ studio")
    world = scene.world
    if not world.node_tree:
        world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()

    def node(kind, x, y):
        item = tree.nodes.new("ShaderNode" + kind)
        item.location = (x, y)
        return item

    coords = node("TexCoord", -980, 0)
    separate = node("SeparateXYZ", -760, 0)
    gradient = node("ValToRGB", -540, 0)
    gradient.color_ramp.elements[0].color = linear_color(bottom)
    gradient.color_ramp.elements[1].color = linear_color(top or bottom)
    path = node("LightPath", -500, 440)
    fill = node("Background", -200, 170)
    fill.inputs["Color"].default_value = (1., 1., 1., 1.)
    fill.inputs["Strength"].default_value = ambient
    bg = node("Background", -200, -30)
    mix = node("MixShader", 35, 160)
    output = node("OutputWorld", 250, 160)
    for a, b in [(coords.outputs["Window"], separate.inputs[0]),
                 (separate.outputs["Y"], gradient.inputs["Fac"]),
                 (gradient.outputs["Color"], bg.inputs["Color"]),
                 (path.outputs["Is Camera Ray"], mix.inputs[0]),
                 (fill.outputs[0], mix.inputs[1]), (bg.outputs[0], mix.inputs[2]),
                 (mix.outputs[0], output.inputs["Surface"])]:
        tree.links.new(a, b)
    if not 0 <= variation <= 1:
        raise ValueError("Choose background variation from 0 to 1.")
    if variation:
        # Broad, camera-only variation. No extra objects or simulated particles.
        noise = node("TexNoise", -710, -330)
        noise.inputs["Scale"].default_value = 4.5
        noise.inputs["Detail"].default_value = 1.1
        extent = min(.74, 1.25 * variation)
        scale = node("MapRange", -450, -330)
        for name, value in (("From Min", .25), ("From Max", .75),
                            ("To Min", 1. - extent), ("To Max", 1. + extent)):
            scale.inputs[name].default_value = value
        tree.links.new(coords.outputs["Window"], noise.inputs["Vector"])
        tree.links.new(noise.outputs["Fac"], scale.inputs["Value"])
        tree.links.new(scale.outputs["Result"], bg.inputs["Strength"])
    world["molviz_gradient"] = True


def studio_lighting(radius, bottom="#E9EFF3", top="#FCFCF9", balance=-.35, contrast=.5,
                    variation=0., brilliance=0., softness=0.):
    if not 0 <= brilliance <= 1 or not 0 <= softness <= 1:
        raise ValueError("Choose brilliance and softness from 0 to 1.")
    if not 0 < radius <= 1e6 or not -1 <= balance <= 1 or not 0 <= contrast <= 1:
        raise ValueError("Choose a positive lighting radius, balance −1 to 1 and contrast 0 to 1.")
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    studio_background(bottom, top, (.5 - contrast * .36) * (1 + .62 * softness), variation)
    bpy.context.view_layer.update()
    basis = scene.camera.matrix_world.to_quaternion()
    sign = -1 if balance <= 0 else 1
    key_size = (2.45 - brilliance) * (1 + .25 * softness)
    rim_power = (24 + contrast * 11) * (1 + 7 * brilliance**2) * (1 - .55 * softness)
    lights = []
    for label, local, strength, size in (
        ("Key", (sign * (1.2 + abs(balance)), 1.85, 2.25), (32 + contrast * 22) * (1 + 1.8 * brilliance), key_size),
        ("Fill", (-sign * 1.8, -.35, 1.45), (15 - contrast * 11) * (1 + .8 * brilliance), 3.),
        ("Rim", (-sign * .75, 1.1, -1.8), rim_power, 1.55),
    ):
        data = bpy.data.lights.new(label, "AREA")
        data.shape, data.size, data.energy = "DISK", size * radius, strength * radius**2
        lamp = bpy.data.objects.new(label, data)
        scene.collection.objects.link(lamp)
        lamp.location = basis @ (Vector(local) * radius)
        lamp.rotation_euler = (-lamp.location).to_track_quat("-Z", "Y").to_euler()
        lights.append(lamp)
    return lights


def atom_geometry(source, bonds, name, material, resname=None, chain=None, atom_radius=.43,
                  bond_radius=.14, subdivisions=2, *, display="uniform", materials=None, orders=(), hetero=True):
    """Draw a bound set of atoms. Only explicit connections inside the selection are drawn."""
    spheres, cylinders = ("hetero", "hetero") if hetero else ("atoms", "bonds")
    selected = {a.serial: a for a in source
                if (resname is None or a.resname == resname) and (chain is None or a.chain == chain)}
    if not selected:
        return []
    if display != "uniform":
        if display not in ("sticks", "filled"):
            raise ValueError("Choose uniform, sticks or filled for hetero groups.")
        palette = materials or {}
        normal = bpy.context.scene.camera.matrix_world.to_quaternion() @ Vector((0., 0., 1.))
        balls, rods = ball_sticks(selected.values(), bonds, orders, space_fill=display == "filled",
                                  camera=tuple(normal))
        objects = []
        label = single_chain(selected.values())
        for element, group in balls.items():
            centers, radii = zip(*group)
            obj = add_spheres(name + " · " + element, centers, radii, palette.get(element, material), subdivisions)
            obj["molviz_atoms"] = len(centers)
            obj["molviz_element"] = element
            objects.append(tag(obj, spheres, single_chain(centers)))
        segments = 24 if subdivisions == 4 else 16 if subdivisions == 3 else 10
        for (element, order), spans in rods.items():
            radius = SINGLE_RADIUS if order == 1 else ROD_RADIUS
            obj = add_bonds(f"{name} · {element} · order {order}", spans, radius,
                            palette.get(element, material), segments=segments)
            obj["molviz_bond_type"] = order
            obj["molviz_spans"] = len(spans)
            objects.append(tag(obj, cylinders, label))
        return objects
    atoms = add_spheres(name, selected.values(), atom_radius, material, subdivisions)
    tag(atoms, spheres, single_chain(selected.values()))
    pairs = [(selected[i], selected[j]) for i, j in bonds if i in selected and j in selected]
    sticks = add_bonds(name + " · bonds", pairs, bond_radius, material)
    tag(sticks, cylinders, single_chain(selected.values()))
    return [atoms, sticks] if sticks else [atoms]


def contour_mesh(density, name, material):
    if not density:
        return None
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(density["vertices"], [], density["faces"])
    mesh.materials.append(material)
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return tag(obj, "density")
