"""Procedural tabletop used by the examples: a fictional fragrance bottle, its
carton further back, and small lamps far behind for bokeh. Metres throughout.

Import from a Blender script: build(width, height, samples) -> camera object.
"""
import math
import random

import bpy


def material(name, color, roughness=0.4, metallic=0.0, emission=0.0, stripes=None):
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:
        mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*color, 1)
        bsdf.inputs["Emission Strength"].default_value = emission
    if stripes:
        # Fine checker detail: something that visibly softens when defocused.
        tex = nodes.new("ShaderNodeTexChecker")
        coords = nodes.new("ShaderNodeTexCoord")
        tex.inputs["Scale"].default_value = stripes
        tex.inputs["Color1"].default_value = (*color, 1)
        tex.inputs["Color2"].default_value = (0.02, 0.02, 0.02, 1)
        links.new(coords.outputs["Object"], tex.inputs["Vector"])
        links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def finish(obj, name, mat, bevel=0.0):
    obj.name = name
    obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments = bevel, 3
    return obj


def cylinder(name, location, radius, depth, mat, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=radius, depth=depth, location=location)
    return finish(bpy.context.object, name, mat, bevel)


def box(name, location, size, mat, turn=0.0, bevel=0.001):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location, rotation=(0, 0, turn))
    obj = bpy.context.object
    obj.data.transform(__import__("mathutils").Matrix.Diagonal((*size, 1)))
    return finish(obj, name, mat, bevel)


def build(width=960, height=540, samples=96, seed=7):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.seed = seed
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "Standard"

    world = bpy.data.worlds.new("world")
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.008, 0.010, 0.016, 1)

    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens, cam_data.sensor_width, cam_data.sensor_fit = 85.0, 36.0, "HORIZONTAL"
    camera = bpy.data.objects.new("Camera", cam_data)
    scene.collection.objects.link(camera)
    camera.location = (0.0, 0.0, 0.085)
    camera.rotation_euler = (math.radians(90), 0, 0)
    scene.camera = camera

    glass = material("amber", (0.55, 0.22, 0.04), roughness=0.18, metallic=0.6)
    label = material("label", (0.85, 0.82, 0.72), roughness=0.6, stripes=260)
    gold = material("gold", (0.9, 0.65, 0.28), roughness=0.25, metallic=1.0)
    carton = material("carton", (0.08, 0.30, 0.34), roughness=0.55, stripes=140)
    table = material("table", (0.09, 0.075, 0.065), roughness=0.35, stripes=45)

    box("Table", (0, 1.5, -0.01), (3.0, 3.4, 0.02), table, bevel=0)
    # Bottle, front face at about 0.60 m.
    cylinder("Bottle", (-0.045, 0.625, 0.040), 0.028, 0.080, glass, 0.004)
    box("Label", (-0.045, 0.596, 0.038), (0.032, 0.002, 0.036), label)
    cylinder("Neck", (-0.045, 0.625, 0.086), 0.009, 0.012, gold, 0.001)
    cylinder("Cap", (-0.045, 0.625, 0.103), 0.015, 0.024, gold, 0.002)
    # Carton, front face at about 1.00 m.
    box("Carton", (0.085, 1.025, 0.070), (0.085, 0.050, 0.140), carton)
    box("Seal", (0.085, 0.999, 0.085), (0.040, 0.002, 0.040), gold)

    rng = random.Random(seed)
    colours = [(1.0, 0.62, 0.25), (1.0, 0.85, 0.6), (0.45, 0.65, 1.0)]
    lamps = [material(f"lamp{i}", c, emission=60.0) for i, c in enumerate(colours)]
    for i in range(46):
        location = (rng.uniform(-0.75, 0.75), rng.uniform(2.9, 3.3), rng.uniform(-0.01, 0.44))
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.005, location=location)
        finish(bpy.context.object, f"Lamp{i:02d}", lamps[i % 3])

    for name, location, energy, size, colour in (
        ("Key", (-0.5, 0.15, 0.55), 6.0, 0.35, (1.0, 0.93, 0.85)),
        ("Rim", (0.55, 1.25, 0.45), 7.0, 0.25, (0.75, 0.85, 1.0)),
        ("Fill", (0.5, 0.2, 0.15), 1.2, 0.5, (0.9, 0.92, 1.0)),
    ):
        light = bpy.data.lights.new(name, "AREA")
        light.energy, light.size, light.color = energy, size, colour
        obj = bpy.data.objects.new(name, light)
        scene.collection.objects.link(obj)
        obj.location = location
        direction = __import__("mathutils").Vector((0.0, 0.8, 0.05)) - obj.location
        obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    return camera
