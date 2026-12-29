"""Run inside Blender by tests/real_blender.py: makes one small scene and saves it. `-- <scene> <file.blend> <folder>`; the folder is
the one the scene's node or cache is given. For Blender 4 and 5."""
import sys

import bpy

which, blend, folder = sys.argv[sys.argv.index("--") + 1:]
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device, sc.cycles.samples = "CPU", 1
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 64, 36, 100
sc.frame_start, sc.frame_end = 1, 3
cube = bpy.data.objects["Cube"]


def save():
    bpy.ops.wm.save_as_mainfile(filepath=blend)


def node():
    if bpy.app.version >= (5, 0, 0):
        tree = bpy.data.node_groups.new("Compositor", "CompositorNodeTree")
        sc.compositing_node_group = tree
    else:
        sc.use_nodes = True
        tree = sc.node_tree
    layers, out = tree.nodes.new("CompositorNodeRLayers"), tree.nodes.new("CompositorNodeOutputFile")
    if bpy.app.version >= (5, 0, 0):
        out.directory, out.file_name = folder, "node_"
        out.file_output_items.new("RGBA", "Image")
    else:
        out.base_path = folder
        out.file_slots[0].path = "node_"
    tree.links.new(layers.outputs["Image"], out.inputs[0])


def cloth():
    save()   # (a cache goes on disk only once the file has a place)
    m = cube.modifiers.new("Cloth", "CLOTH")
    cache = m.point_cache
    cache.frame_start, cache.frame_end = 1, 3
    cache.use_disk_cache = True
    assert cache.use_disk_cache, "the cache is on disk"


def fluid():
    save()
    m = cube.modifiers.new("Fluid", "FLUID")
    m.fluid_type = "DOMAIN"
    d = m.domain_settings
    d.domain_type, d.resolution_max = "GAS", 16
    d.cache_frame_start, d.cache_frame_end = 1, 3
    d.cache_type = "REPLAY"
    d.cache_directory = folder


{"plain": lambda: None, "node": node, "cloth": cloth, "fluid": fluid}[which]()
save()
print("MADE", bpy.app.version_string, flush=True)
