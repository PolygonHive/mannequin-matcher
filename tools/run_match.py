"""Run the add-on's Match and Export FBX operators on an FBX, in Blender in the background, without installing it.

    blender -b --factory-startup --python tools/run_match.py -- IN.fbx OUT.fbx TARGET HEIGHT_CM
"""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import polygonhive_mannequin_matcher as addon  # noqa: E402

src, out, target, height = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
addon.register()
bpy.ops.import_scene.fbx(filepath=src)
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
bpy.context.view_layer.objects.active = arm
settings = bpy.context.scene.polygonhive_matcher
settings.target = target
settings.height = float(height)
print("MATCH", bpy.ops.polygonhive.match_mannequin())
print("EXPORT", bpy.ops.polygonhive.export_fbx(filepath=out))
bpy.ops.wm.save_as_mainfile(filepath=os.path.splitext(out)[0] + ".blend")
