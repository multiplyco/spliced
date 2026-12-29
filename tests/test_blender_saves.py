"""What a .blend would save by itself is looked at before a frame is rendered (spliced/blender/render.py). Blender is never
started: render.py runs in a Python of its own against a made-up `bpy`, a scene built from plain objects. That the real Blender
has these fields is read from its source, not tested here."""
import json, os, shutil, subprocess, sys, tempfile, unittest

import support

RENDER = os.path.join(support.TOOLS, "blender", "render.py")

# A plain scene in Blender 5. Each test's own lines come after it, and change it
WORLD = """
import os, sys, types
O = types.SimpleNamespace
script, OUT, deps, tools, blend, outside, project, change = sys.argv[1:]
def node(kind, name="Node", **k): return O(bl_idname=kind, name=name, **k)
def tree(*nodes, name="Compositor"): return O(name=name, bl_idname="CompositorNodeTree", nodes=list(nodes), library=None)
def output(directory, file_name="", *items, name="File Output"):
    return node("CompositorNodeOutputFile", name, directory=directory, file_name=file_name, file_output_items=[O(name=i) for i in items])
def output4(base_path, *paths, kind="PNG", name="File Output"):
    return node("CompositorNodeOutputFile", name, base_path=base_path, file_slots=[O(path=p) for p in paths], format=O(file_format=kind))
def cache(**k): return O(**{"use_disk_cache": False, "use_external": False, "filepath": "", **k})
def mod(kind, **k): return O(type=kind, name="Mod", **k)
def bake(**k): return O(**{"bake_target": "INHERIT", "use_custom_path": False, "directory": "", **k})
def thing(*modifiers, particles=(), **k): return O(**{"name": "Cube", "library": None, "modifiers": list(modifiers), "particle_systems": list(particles), **k})
rendered = []
scene = O(name="Scene", library=None, rigidbody_world=None, frame_start=1, frame_end=3, objects=[], frame_set=lambda k: None, compositing_node_group=tree(
    node("CompositorNodeRLayers"), node("NodeGroupOutput")),
    render=O(engine="BLENDER_EEVEE", filepath="", image_settings=O(file_format="PNG")))
bpy = types.ModuleType("bpy")
bpy.context = O(scene=scene)
bpy.data = O(filepath=blend, scenes=[scene], node_groups=[], objects=[])
bpy.app = O(version_string="5.3.0", handlers=O(render_pre=[], render_post=[]))
bpy.utils = O(blend_paths=lambda absolute: [])
bpy.ops = O(render=O(render=lambda **k: rendered.append(k)))
sys.modules["bpy"] = bpy
def four():   # the scene as Blender 4 has it
    scene.node_tree = scene.compositing_node_group
    del scene.compositing_node_group
    bpy.app.version_string = "4.5.0"
def nodes(*n):
    (scene.compositing_node_group if hasattr(scene, "compositing_node_group") else scene.node_tree).nodes.extend(n)
exec(change)
sys.argv = ["blender", "--", "--out", OUT, "--deps", deps, "--tools", tools, *(["--project", project] if project else [])]
try:
    exec(compile(open(script).read(), script, "exec"), {"__name__": "__main__"})
finally:
    print("RENDERED", len(rendered))
"""


class BlenderSavesTest(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.out, self.outside = os.path.join(self.root, "project", "film", "takes", "hall", "t1"), os.path.join(self.root, "outside")
        self.project = os.path.join(self.root, "project")
        for p in (self.out, self.outside, os.path.join(self.project, "assets")):
            os.makedirs(p)
        self.blend = os.path.join(self.project, "assets", "hall.blend")

    def run_it(self, change):
        deps = os.path.join(self.out, ".deps.json")
        if os.path.exists(deps):
            os.remove(deps)
        r = subprocess.run([sys.executable, "-c", WORLD, RENDER, self.out, deps, support.TOOLS, self.blend, self.outside, self.project, change],
                           cwd=os.path.dirname(self.blend), capture_output=True, text=True, timeout=30)
        try:
            with open(deps) as f:
                said = json.load(f).get("refused")
        except OSError:
            self.fail(r.stderr)
        return r, said

    def renders(self, change):
        r, said = self.run_it(change)
        self.assertEqual((r.returncode, said), (0, None), r.stderr)
        self.assertIn("RENDERED 1", r.stdout)

    def refuses(self, change, *words):
        r, said = self.run_it(change)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("RENDERED 0", r.stdout)
        self.assertNotIn("Traceback", r.stderr)
        for w in words:
            self.assertIn(w, said or "")
        self.assertNotIn(self.root, said, "a sentence, not a path of this machine")

    def test_an_ordinary_scene_renders(self):
        self.renders("")
        self.renders("four()")
        self.renders("four(); scene.node_tree = None")
        self.renders("scene.compositing_node_group = None")

    def test_a_file_output_node_outside_the_take(self):
        self.refuses("nodes(output(outside, 'cube', name='Beauty\\n pass'))", 'File Output node "Beauty pass"', "Remove the node")
        self.refuses("nodes(output('//pictures'))", "outside this scene's take")
        self.refuses("nodes(output(''))", "outside this scene's take")
        self.refuses("nodes(output(OUT, '../cube'))", "outside this scene's take")
        self.refuses("nodes(output(OUT, 'cube', '/../../x'))", "outside this scene's take")
        self.refuses("nodes(output(OUT + '2'))", "outside this scene's take")

    def test_a_file_output_node_outside_the_take_in_blender_4(self):
        self.refuses("four(); nodes(output4(outside, 'Image'))", "outside this scene's take")
        self.refuses("four(); nodes(output4(OUT, 'Image', '../../x'))", "outside this scene's take")
        self.refuses("four(); nodes(output4(OUT, kind='OPEN_EXR_MULTILAYER'))", "outside this scene's take")   # (saved as t10001.exr, beside it)

    def test_a_file_output_node_in_the_take(self):
        self.renders("nodes(output(OUT, 'depth_', 'Image'))")
        self.renders("nodes(output('//../film/takes/hall/t1'))")
        self.renders("four(); nodes(output4(OUT, 'Image'))")
        self.renders("four(); nodes(output4(OUT + '/layers', 'Image', kind='OPEN_EXR_MULTILAYER'))")

    def test_a_place_that_cant_be_told_is_outside(self):
        self.refuses("nodes(output(OUT, '{blend_name}'))", "outside this scene's take")
        self.refuses("nodes(output(OUT + '/' + 'a' * 1000))", "outside this scene's take")
        self.refuses("t = tree(output('//../film/takes/hall/t1')); t.library = O(); bpy.data.node_groups.append(t)", "outside this scene's take")

    @unittest.skipIf(os.name == "nt", "links and slashes as a Mac and Linux have them")
    def test_a_link_in_the_take_doesnt_lead_out(self):
        os.symlink("0001.png", os.path.join(self.out, "same.png"))
        self.renders("")
        os.symlink(self.outside, os.path.join(self.out, "away"))
        self.refuses("", "this take's folder holds a link")
        os.remove(os.path.join(self.out, "away"))
        os.makedirs(os.path.join(self.out, "layers"))
        os.symlink(self.outside, os.path.join(self.out, "layers", "away"))
        self.refuses("nodes(output(OUT + '/layers/away', 'cube'))", "outside this scene's take")
        self.refuses("nodes(output(OUT + '/layers/away/../deeper', 'cube'))", "outside this scene's take")
        self.refuses("nodes(output(OUT, 'a\\\\..\\\\..\\\\x'))", "outside this scene's take")

    def test_every_compositor_is_looked_at(self):
        inner = "g = tree(output(outside, name='Deep')); "
        self.refuses(inner + "nodes(node('CompositorNodeGroup', node_tree=tree(node('CompositorNodeGroup', node_tree=g))))", '"Deep"')
        self.refuses(inner + "bpy.data.node_groups.append(g)", '"Deep"')
        self.refuses(inner + "nodes(node('AddOnGroup', node_tree=g))", '"Deep"')
        self.refuses(inner + "bpy.data.scenes.append(O(name='Other', rigidbody_world=None, compositing_node_group=g))", '"Deep"')
        self.renders("g = tree(name='Loop'); g.nodes.append(node('CompositorNodeGroup', node_tree=g)); nodes(*g.nodes)")
        self.renders("bpy.data.node_groups.append(O(name='Rocks', bl_idname='GeometryNodeTree'))")

    def test_a_simulation_cache(self):
        for where in ("bpy.data.objects.append(thing(mod('CLOTH', point_cache=C)))", "bpy.data.objects.append(thing(mod('SOFT_BODY', point_cache=C)))",
                      "bpy.data.objects.append(thing(particles=[O(name='Dust', cloth=None, point_cache=C)]))",
                      "bpy.data.objects.append(thing(particles=[O(name='Hair', cloth=O(point_cache=C), point_cache=cache())]))",
                      "bpy.data.objects.append(thing(mod('DYNAMIC_PAINT', canvas_settings=O(canvas_surfaces=[O(point_cache=C)]))))",
                      "scene.rigidbody_world = O(point_cache=C)"):
            with self.subTest(where):
                self.renders("C = cache(); " + where)   # (in memory)
                self.renders("C = cache(use_disk_cache=True); " + where)   # (beside the .blend)
                self.renders("C = cache(use_external=True, filepath='//../caches/one'); " + where)
                self.refuses("C = cache(use_external=True, filepath=outside); " + where, "keeps its cache outside the project")
        self.refuses("scene.rigidbody_world = O(point_cache=cache(use_external=True, filepath='//../../elsewhere'))", "keeps its cache outside the project")
        self.renders("bpy.data.objects.append(thing(mod('DYNAMIC_PAINT', canvas_settings=None), mod('SUBSURF')))")

    def test_a_simulation_cache_in_a_place_that_cant_be_told(self):
        put = "bpy.data.objects.append(thing(mod('CLOTH', point_cache=cache(%s))%s))"
        self.refuses(put % ("use_external=True", ""), "a place that can't be told")
        self.refuses(put % ("use_disk_cache=True", ", library=O()"), "a place that can't be told")
        self.refuses(put % ("use_external=True, filepath='//caches/{blend_name}'", ""), "a place that can't be told")
        self.refuses("bpy.data.filepath = ''; " + put % ("use_disk_cache=True", ""), "a place that can't be told")
        self.refuses("project = ''; " + put % ("use_disk_cache=True", ""), "a place that can't be told")

    @unittest.skipIf(os.name == "nt", "links as a Mac and Linux have them")
    def test_a_link_in_the_project_doesnt_lead_a_cache_out(self):
        os.makedirs(os.path.join(self.project, "assets", "cache_fluid"))
        os.symlink(self.outside, os.path.join(self.project, "assets", "cache_fluid", "data"))
        self.refuses("bpy.data.objects.append(thing(mod('FLUID', fluid_type='DOMAIN', domain_settings=O(cache_directory='//cache_fluid'))))", "outside the project")
        os.symlink(self.outside, os.path.join(self.project, "assets", "blendcache_hall"))
        self.refuses("bpy.data.objects.append(thing(mod('CLOTH', point_cache=cache(use_disk_cache=True))))", "keeps its cache outside the project")

    def test_a_fluid_simulation(self):
        put = "bpy.data.objects.append(thing(mod('FLUID', fluid_type='DOMAIN', domain_settings=O(cache_directory=%s))))"
        self.renders(put % "'//cache_fluid'")
        self.refuses(put % "outside", 'the modifier "Mod" of the object "Cube" keeps its fluid cache outside the project')
        self.refuses(put % "''", "a place that can't be told")
        self.renders("bpy.data.objects.append(thing(mod('FLUID', fluid_type='FLOW')))")

    def test_a_geometry_nodes_bake(self):
        put = "bpy.data.objects.append(thing(mod('NODES', bake_target=%r, bake_directory=%s, bakes=[%s])))"
        self.renders(put % ("PACKED", "''", "bake()"))
        self.renders(put % ("DISK", "outside", ""))   # (nothing to bake)
        self.renders(put % ("DISK", "''", "bake()"))   # (beside the .blend)
        self.renders(put % ("DISK", "'//bakes'", "bake()"))
        self.refuses(put % ("DISK", "outside", "bake()"), "keeps its bake outside the project")
        self.refuses(put % ("PACKED", "outside", "bake(bake_target='DISK')"), "keeps its bake outside the project")
        self.refuses(put % ("DISK", "'//bakes'", "bake(use_custom_path=True, directory=outside)"), "keeps its bake outside the project")

    def test_what_isnt_known_is_refused_with_the_versions_it_was_written_for(self):
        for change in ("del scene.compositing_node_group",
                       "nodes(node('CompositorNodeOutputFile', folder=OUT))",
                       "n = output(OUT); del n.directory; nodes(n)",
                       "nodes(node('CompositorNodeSaveImage', base_path=OUT))",
                       "nodes(O(name='No kind'))",
                       "nodes(node('CompositorNodeGroup'))",
                       "bpy.data.objects.append(thing(mod('CLOTH')))",
                       "bpy.data.objects.append(thing(mod('CLOTH', point_cache=O(use_disk_cache=False))))",
                       "bpy.data.objects.append(thing(mod('NODES')))",
                       "bpy.data.objects.append(thing(mod('NODES', bakes=[bake()])))",
                       "bpy.data.objects.append(thing(mod('NODES', bake_target='CLOUD', bakes=[bake()])))",
                       "bpy.data.objects.append(thing(mod('FLUID', fluid_type='DOMAIN', domain_settings=None)))",
                       "o = thing(); del o.particle_systems; bpy.data.objects.append(o)",
                       "del scene.rigidbody_world",
                       "bpy.data.objects = None"):
            with self.subTest(change):
                self.refuses(change, "written for Blender 4.2 to 5.3", "this is Blender 5.3.0")


if __name__ == "__main__":
    unittest.main()
