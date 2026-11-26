"""Unreal Editor Python: write a skeletal mesh's reference pose as one target of poses.json: each bone's global
(component-space) location in cm and rotation as a quaternion [x, y, z, w]. Reads only.

    py "tools/dump_reference_pose.py" /Game/Path/SKM_Mesh C:/path/out.json

The shipped targets came from SKM_Manny_Simple (UE5) and SKM_UEFN_Mannequin (UEFN). Merge an output into
poses.json under its target key.
"""
import json
import sys

import unreal

mod = unreal.SkeletonModifier()
mod.set_skeletal_mesh(unreal.load_asset(sys.argv[1]))
out = {}
for name in mod.get_all_bone_names():
    g = mod.get_bone_transform(name, True)
    t, q = g.translation, g.rotation
    out[str(name)] = {"t": [round(t.x, 4), round(t.y, 4), round(t.z, 4)],
                      "q": [round(q.x, 7), round(q.y, 7), round(q.z, 7), round(q.w, 7)]}
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as fh:
    json.dump(out, fh, indent=1, sort_keys=True)
print("%d bones written to %s" % (len(out), sys.argv[2]))
