"""Run inside Blender by tests/real_blender.py: makes one small scene and saves it. `-- <scene> <file.blend> <folder>`; the folder is
the one the scene's node or cache is given. Written for Blender 5."""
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
    tree = bpy.data.node_groups.new("Compositor", "CompositorNodeTree")
    sc.compositing_node_group = tree
    layers, out = tree.nodes.new("CompositorNodeRLayers"), tree.nodes.new("CompositorNodeOutputFile")
    out.directory, out.file_name = folder, "node_"
    out.file_output_items.new("RGBA", "Image")
    tree.links.new(layers.outputs["Image"], out.inputs[0])


def cloth(bake):
    save()   # (a cache goes on disk only once the file has a place)
    m = cube.modifiers.new("Cloth", "CLOTH")
    cache = m.point_cache
    cache.frame_start, cache.frame_end = 1, 3
    cache.use_disk_cache = True
    if bake:
        with bpy.context.temp_override(scene=sc, active_object=cube, object=cube, point_cache=cache):
            bpy.ops.ptcache.bake(bake=True)
        assert cache.is_baked, "the cloth is baked"
    assert cache.use_disk_cache, "the cache is on disk"


def fluid(bake):
    save()
    m = cube.modifiers.new("Fluid", "FLUID")
    m.fluid_type = "DOMAIN"
    d = m.domain_settings
    d.domain_type, d.resolution_max = "GAS", 16
    d.cache_frame_start, d.cache_frame_end = 1, 3
    d.cache_type = "ALL" if bake else "REPLAY"
    d.cache_directory = folder
    if bake:
        with bpy.context.temp_override(scene=sc, active_object=cube, object=cube):
            bpy.ops.fluid.bake_all()
        assert d.has_cache_baked_data, "the fluid is baked"


{"plain": lambda: None, "node": node, "cloth": lambda: cloth(False), "cloth-baked": lambda: cloth(True),
 "fluid": lambda: fluid(False), "fluid-baked": lambda: fluid(True)}[which]()
save()
print("MADE", bpy.app.version_string, flush=True)
