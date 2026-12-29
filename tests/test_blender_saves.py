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
def cache(**k): return O(**{"use_disk_cache": False, "use_external": False, "filepath": "", "name": "", "point_caches": [], **k})
def mod(kind, **k): return O(type=kind, name="Mod", **k)
def bake(**k): return O(**{"bake_target": "INHERIT", "use_custom_path": False, "directory": "", **k})
def thing(*modifiers, particles=(), **k): return O(**{"name": "Cube", "library": None, "modifiers": list(modifiers), "particle_systems": list(particles), **k})
def layer(mode="EDITOR", name="ViewLayer", *sets): return O(name=name, freestyle_settings=O(mode=mode, modules=[], linesets=[O(name=n) for n in sets]))
def osl(path, mode="EXTERNAL"): return node("ShaderNodeScript", "Script", mode=mode, filepath=path)
def shader(*nodes): return O(name="Paint", bl_idname="ShaderNodeTree", library=None, nodes=list(nodes))
rendered = []
scene = O(name="Scene", library=None, rigidbody_world=None, frame_start=1, frame_end=3, objects=[], frame_set=lambda k: None, compositing_node_group=tree(
    node("CompositorNodeRLayers"), node("NodeGroupOutput")),
    view_layers=[layer()], render=O(use_freestyle=False, engine="BLENDER_EEVEE", filepath="", image_settings=O(file_format="PNG")))
bpy = types.ModuleType("bpy")
bpy.context = O(scene=scene)
bpy.data = O(filepath=blend, scenes=[scene], node_groups=[], objects=[], materials=[], worlds=[], lights=[], linestyles=[], cameras=[O(name='Lens', library=None)])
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
sys.argv = ["blender", "--", "--out", OUT, "--deps", deps, "--tools", tools, *(["--project", project] if project else []), *(["--closed"] if "CLOSED" in change else [])]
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

    def test_in_the_lock_a_file_blender_cant_read_is_named(self):
        shut, ok = os.path.join(self.outside, "wood.png"), os.path.join(self.project, "assets", "ok.png")
        for p in (shut, ok):
            with open(p, "w") as f:
                f.write("x")
        uses = "bpy.utils.blend_paths = lambda absolute: {}\n"
        # (closed as the lock closes it: opening it says no)
        lock = f"""CLOSED = 1
import builtins
was, ls = builtins.open, os.listdir
def no(p):
    if str(p).startswith({self.outside!r}): raise PermissionError(1, "no", p)
def held(p, *a, **k):
    no(p)
    return was(p, *a, **k)
def listed(p="."):
    no(p)
    return ls(p)
builtins.open, os.listdir = held, listed
"""
        gone, tiles = os.path.join(self.project, "gone.png"), os.path.join(self.outside, "wall.<UDIM>.png")
        self.renders(lock + uses.format([ok, gone]))
        self.renders(uses.format([shut]))
        r, said = self.run_it(lock + uses.format([ok, shut]))
        self.assertIn(f"it uses a file Blender can't read here, from outside the project: {shut}. Put it in the project", said)
        self.assertIn("RENDERED 0", r.stdout)
        self.assertIn("2 files", self.run_it(lock + uses.format([shut, tiles]))[1])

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
        self.refuses("four(); nodes(output4(OUT, kind='OPEN_EXR_MULTILAYER'))", "outside this scene's take")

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
        self.refuses(inner + "bpy.data.scenes.append(O(name='Other', rigidbody_world=None, compositing_node_group=g, view_layers=[], render=scene.render))", '"Deep"')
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
                self.refuses("C = cache(filepath=outside); " + where, "keeps its cache outside the project")
        self.refuses("scene.rigidbody_world = O(point_cache=cache(use_external=True, filepath='//../../elsewhere'))", "keeps its cache outside the project")
        self.renders("bpy.data.objects.append(thing(mod('DYNAMIC_PAINT', canvas_settings=None), mod('SUBSURF')))")

    def test_a_simulation_cache_in_a_place_that_cant_be_told(self):
        put = "bpy.data.objects.append(thing(mod('CLOTH', point_cache=cache(%s))%s))"
        self.refuses(put % ("use_external=True", ""), "a place that can't be told")
        self.refuses(put % ("use_external=True, filepath='//caches/{blend_name}'", ""), "a place that can't be told")
        self.refuses("bpy.data.filepath = ''; " + put % ("use_disk_cache=True", ""), "a place that can't be told")
        self.refuses("project = ''; " + put % ("use_disk_cache=True", ""), "a place that can't be told")

    def test_every_cache_in_the_list(self):
        put = "bpy.data.objects.append(thing(mod('CLOTH', point_cache=cache(point_caches=[cache(), cache(%s)]))))"
        self.renders(put % "use_disk_cache=True, name='Take 2'")
        self.refuses(put % "filepath=outside", "keeps its cache outside the project")
        self.refuses(put % "name='a/b'", "slash in its name")

    def test_the_cache_of_a_linked_object(self):
        put = "bpy.data.objects.append(thing(mod('CLOTH', point_cache=cache(%s)), library=O(filepath=%s)))"
        inside, away = ("'//../library/flags.blend'", "project + '/library/flags.blend'"), ("outside + '/flags.blend'", "'//../../outside/flags.blend'")
        for how in ("", "use_disk_cache=True", "filepath='//caches'", "use_external=True, filepath='//caches'"):
            with self.subTest(how):
                for library in inside:
                    self.renders(put % (how, library))
                for library in away:
                    self.refuses(put % (how, library), 'the object "Cube" keeps its cache outside the project', "bring the .blend it is linked from into the project")
        self.refuses(put % ("use_external=True, filepath='//../caches'", "'//../flags.blend'"), "keeps its cache outside the project")   # (beside this .blend it is in)
        self.refuses(put % ("use_external=True, filepath='//../caches'", "project + '/library/deep/flags.blend'") + "; bpy.data.filepath = project + '/hall.blend'",
                     "keeps its cache outside the project")   # (and beside the library it is)
        self.refuses(put % ("use_external=True, filepath=outside", inside[0]), "keeps its cache outside the project")
        for library in ("''", "'//{blend_name}.blend'"):
            self.refuses(put % ("", library), "a place that can't be told")

    @unittest.skipIf(os.name == "nt", "links as a Mac and Linux have them")
    def test_a_link_beside_a_library_doesnt_lead_a_cache_out(self):
        os.makedirs(os.path.join(self.project, "library"))
        os.symlink(self.outside, os.path.join(self.project, "library", "blendcache_flags"))
        self.refuses("bpy.data.objects.append(thing(mod('CLOTH', point_cache=cache()), library=O(filepath='//../library/flags.blend')))", "keeps its cache outside the project")

    @unittest.skipIf(os.name == "nt", "links as a Mac and Linux have them")
    def test_a_link_in_the_project_doesnt_lead_a_cache_out(self):
        os.makedirs(os.path.join(self.project, "assets", "cache_fluid"))
        os.symlink(self.outside, os.path.join(self.project, "assets", "cache_fluid", "data"))
        self.refuses("bpy.data.objects.append(thing(mod('FLUID', fluid_type='DOMAIN', domain_settings=O(cache_directory='//cache_fluid'))))", "outside the project")
        os.symlink(self.outside, os.path.join(self.project, "assets", "blendcache_hall"))
        self.refuses("bpy.data.objects.append(thing(mod('CLOTH', point_cache=cache(use_disk_cache=True))))", "keeps its cache outside the project")
        self.refuses("bpy.data.objects.append(thing(mod('CLOTH', point_cache=cache(use_external=True, filepath='//caches'))))", "keeps its cache outside the project")

    def test_a_caches_own_name(self):
        for name in ("a/b", "../b", "a\\b"):
            with self.subTest(name):
                self.refuses(f"bpy.data.objects.append(thing(mod('CLOTH', point_cache=cache(use_disk_cache=True, name={name!r}))))", "slash in its name")
                self.refuses(f"bpy.data.objects.append(thing(mod('CLOTH', point_cache=cache(use_external=True, filepath='//caches', name={name!r}))))", "slash in its name")
        self.renders("bpy.data.objects.append(thing(mod('CLOTH', point_cache=cache(use_disk_cache=True, name='Flag, take 2'))))")

    def test_a_fluids_folder_holds_nothing_else(self):
        put = "bpy.data.objects.append(thing(mod('FLUID', fluid_type='DOMAIN', domain_settings=O(cache_directory=%r))))"
        for where in ("//.", "//../", self.project, "//../film"):
            with self.subTest(where):
                self.refuses(put % where, "a folder that holds other things")
        fluid = os.path.join(self.project, "assets", "cache_fluid")
        for n in ("config", "data", "guiding", "mesh", "noise", "particles", "script"):
            os.makedirs(os.path.join(fluid, n))
        self.renders(put % "//cache_fluid")
        with open(os.path.join(fluid, "notes.txt"), "w") as f:
            f.write("somebody's")
        self.refuses(put % "//cache_fluid", "a folder that holds other things")

    def test_an_osl_script_in_a_file(self):
        for where in ("bpy.data.materials.append(O(name='Paint', library=None, node_tree=shader(S)))", "bpy.data.worlds.append(O(name='Sky', library=None, node_tree=shader(S)))",
                      "bpy.data.lights.append(O(name='Sun', library=None, node_tree=shader(S)))", "bpy.data.linestyles.append(O(name='Line', library=None, node_tree=shader(S)))",
                      "bpy.data.node_groups.append(shader(S))"):
            with self.subTest(where):
                self.refuses("S = osl(outside + '/paint.osl'); " + where, "OSL script outside the project")
                self.refuses("S = osl('//../../paint.osl'); " + where, "OSL script outside the project")
                self.renders("S = osl('//paint.osl'); " + where)
                self.refuses("S = osl(outside + '/paint.osl', 'INTERNAL'); " + where, "OSL script outside the project")
                self.renders("S = osl('', 'INTERNAL'); " + where)
        camera = "bpy.data.cameras.append(O(name='Fisheye', library=None, custom_mode=%r, custom_filepath=%s))"
        self.refuses(camera % ("EXTERNAL", "outside + '/lens.osl'"), 'the camera "Fisheye" uses an OSL script outside the project')
        self.renders(camera % ("EXTERNAL", "'//lens.osl'"))
        self.refuses(camera % ("INTERNAL", "outside + '/lens.osl'"), 'the camera "Fisheye" uses an OSL script outside the project')
        self.renders(camera % ("INTERNAL", "''"))
        self.renders("bpy.data.materials.append(O(name='Plain', library=None, node_tree=None))")

    @unittest.skipIf(os.name == "nt", "links as a Mac and Linux have them")
    def test_what_is_made_of_an_osl_script_stays_in_the_project_too(self):
        for n in ("paint.oso", "ink.osl"):
            os.symlink(os.path.join(self.outside, n), os.path.join(self.project, "assets", n))
        self.refuses("bpy.data.materials.append(O(name='Ink', library=None, node_tree=shader(osl('//ink.osl'))))", "OSL script outside the project")
        self.refuses("bpy.data.materials.append(O(name='Paint', library=None, node_tree=shader(osl('//paint.osl'))))", "OSL script outside the project")

    def test_freestyle(self):
        on = "scene.render.use_freestyle = True; "
        self.renders("scene.view_layers = [layer('SCRIPT')]")   # (off)
        self.renders(on + "scene.view_layers = [layer('EDITOR', \"Ink's\", 'Outer lines')]")
        self.refuses(on + "scene.view_layers = [layer(), layer('SCRIPT', 'Ink')]", "Freestyle's Python scripting mode isn't rendered; use the Parameter Editor", '"Ink"')
        self.refuses(on + "scene.view_layers = [layer('EDITOR', 'In' + chr(92) + 'k')]", "a backslash in its name")
        self.refuses(on + "scene.view_layers = [layer('EDITOR', 'Ink', 'Outer', 'li' + chr(92) + 'nes')]", "a backslash in its name")
        module = "scene.view_layers[0].freestyle_settings.modules.append(O(script=%s))"
        self.refuses(on + module % "O(name='style.py')", "use the Parameter Editor", 'The view layer "ViewLayer" has a style module')
        self.renders(on + module % "None")   # (an empty slot)
        self.renders(module % "O(name='style.py')")   # (Freestyle is off)
        self.refuses("bpy.data.scenes.append(O(name='Other', rigidbody_world=None, compositing_node_group=None, render=O(use_freestyle=True), "
                     "view_layers=[layer('SCRIPT')]))", "use the Parameter Editor")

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
                       "bpy.data.objects.append(thing(mod('CLOTH', point_cache=cache()), library=O()))",
                       "bpy.data.objects.append(thing(mod('NODES')))",
                       "bpy.data.objects.append(thing(mod('NODES', bakes=[bake()])))",
                       "bpy.data.objects.append(thing(mod('NODES', bake_target='CLOUD', bake_directory='//bakes', bakes=[bake()])))",
                       "bpy.data.objects.append(thing(mod('NODES', bake_target='PACKED', bake_directory='//bakes', bakes=[bake(bake_target='CLOUD')])))",
                       "c = cache(); del c.point_caches; scene.rigidbody_world = O(point_cache=c)",
                       "c = cache(); del c.name; scene.rigidbody_world = O(point_cache=c)",
                       "del scene.render.use_freestyle",
                       "scene.render.use_freestyle = True; del scene.view_layers[0].freestyle_settings.mode",
                       "scene.render.use_freestyle = True; del scene.view_layers[0].freestyle_settings.linesets",
                       "del bpy.data.materials",
                       "scene.render.use_freestyle = True; del scene.view_layers[0].freestyle_settings.modules",
                       "s = osl('//a.osl'); del s.filepath; bpy.data.node_groups.append(shader(s))",
                       "bpy.data.objects.append(thing(mod('FLUID', fluid_type='DOMAIN', domain_settings=None)))",
                       "o = thing(); del o.particle_systems; bpy.data.objects.append(o)",
                       "del scene.rigidbody_world",
                       "bpy.data.objects = None"):
            with self.subTest(change):
                self.refuses(change, "written for Blender 4.2 to 5.3", "this is Blender 5.3.0")


if __name__ == "__main__":
    unittest.main()
