"""Match a rig with UE5 Mannequin bone names to the UE5 or UEFN mannequin's reference pose, for import onto that
mannequin's skeleton in Unreal.

After `match`, the rig's rest pose and every shared bone's orientation equal the mannequin's, so Unreal's animations,
retargeter, sockets and hand IK made for the mannequin fit it. Unreal's axes map to Blender's by flipping Y; an FBX
exported with `export_fbx` carries bone frames F as Unreal rotations D F D (D = flip Y), so a bone takes the
mannequin's rotation U with F = D U D.
"""
import json
import os

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

TARGETS = {"UE5": "UE5 Mannequin (Manny / Quinn)", "UEFN": "UEFN Mannequin"}
D = Matrix(((1, 0, 0), (0, -1, 0), (0, 0, 1)))

# Each bone turns so the line to its aim child points as on the mannequin; the hands also roll so the
# index-to-pinky knuckle line matches.
AIM = {}
_SPINE = ["spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "neck_02", "head"]
AIM.update(zip(_SPINE[:-1], _SPINE[1:]))
for _s in ("l", "r"):
    AIM.update({"clavicle_" + _s: "upperarm_" + _s, "upperarm_" + _s: "lowerarm_" + _s,
                "lowerarm_" + _s: "hand_" + _s, "hand_" + _s: "middle_metacarpal_" + _s,
                "thigh_" + _s: "calf_" + _s, "calf_" + _s: "foot_" + _s, "foot_" + _s: "ball_" + _s,
                "thumb_01_" + _s: "thumb_02_" + _s, "thumb_02_" + _s: "thumb_03_" + _s})
    for _f in ("index", "middle", "ring", "pinky"):
        AIM.update({"%s_metacarpal_%s" % (_f, _s): "%s_01_%s" % (_f, _s),
                    "%s_01_%s" % (_f, _s): "%s_02_%s" % (_f, _s), "%s_02_%s" % (_f, _s): "%s_03_%s" % (_f, _s)})
ROLL = {"hand_l": ("index_metacarpal_l", "pinky_metacarpal_l"), "hand_r": ("index_metacarpal_r", "pinky_metacarpal_r")}
# Feet stay flat instead: the toes turn to the mannequin's heading on the ground and the sole, flat in the rest pose
# the character comes in with, is set level again after the legs move.
FEET = {"foot_l": "ball_l", "foot_r": "ball_r"}
REQUIRED = ["root", "pelvis", "spine_01", "head", "upperarm_l", "upperarm_r", "hand_l", "hand_r", "thigh_l", "thigh_r"]


class MatchError(Exception):
    pass


def load_pose(target):
    with open(os.path.join(os.path.dirname(__file__), "poses.json"), encoding="utf-8") as fh:
        return json.load(fh)[target]


def quat_matrix(q):
    x, y, z, w = q
    return Quaternion((w, x, y, z)).to_matrix()


def skinned_meshes(arm):
    return [o for o in bpy.data.objects if o.type == "MESH" and o.visible_get()
            and any(m.type == "ARMATURE" and m.object == arm for m in o.modifiers)]


def mesh_height(meshes):
    zs = [(o.matrix_world @ Vector(c)).z for o in meshes for c in o.bound_box]
    return max(zs) - min(zs)


def check(arm):
    """Raise MatchError with what blocks matching; return the skinned meshes."""
    if arm is None or arm.type != "ARMATURE":
        raise MatchError("Select the character's armature.")
    missing = [b for b in REQUIRED if b not in arm.data.bones]
    if missing:
        raise MatchError("The armature lacks UE5 Mannequin bones: %s." % ", ".join(missing))
    meshes = skinned_meshes(arm)
    if not meshes:
        raise MatchError("No visible mesh is skinned to this armature.")
    keyed = [o.name for o in meshes if o.data.shape_keys]
    if keyed:
        raise MatchError("Shape keys can't follow a new rest pose; remove them first: %s." % ", ".join(keyed))
    return meshes


def remove_extra_bones(arm, meshes, pose):
    """Remove the bones the target lacks, adding their skin weights to the nearest ancestor it has. Unreal adds
    a mesh's unknown bones to the target Skeleton on import, which changes the Skeleton and every animation on it.
    Returns the removed bones' names."""
    def keeper(bone):
        b = bone.parent
        while b is not None and b.name not in pose:
            b = b.parent
        return b

    extra = [b for b in arm.data.bones if b.name not in pose]
    moves = {b.name: keeper(b) for b in extra}
    for o in meshes:
        for name, dest in moves.items():
            src = o.vertex_groups.get(name)
            if src is None:
                continue
            if dest is None:
                raise MatchError("Bone %s has no parent the mannequin has, so its weights can't move." % name)
            tgt = o.vertex_groups.get(dest.name) or o.vertex_groups.new(name=dest.name)
            for v in o.data.vertices:
                for g in v.groups:
                    if g.group == src.index and g.weight > 0:
                        tgt.add([v.index], g.weight, "ADD")
            o.vertex_groups.remove(src)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for name in moves:
        eb = arm.data.edit_bones[name]
        for child in eb.children:
            child.parent = eb.parent
        arm.data.edit_bones.remove(eb)
    bpy.ops.object.mode_set(mode="OBJECT")
    return list(moves)


def set_centimeters(scene):
    """Scene units in centimeters, so an FBX export carries scale 1 on every bone."""
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    scene.unit_settings.length_unit = "CENTIMETERS"


def scale_and_apply(arm, meshes, height_cm):
    """Scale the character to height_cm scene units (cm) and apply every transform."""
    factor = height_cm / mesh_height(meshes)
    top = [o for o in [arm] + meshes if o.parent is None or o.parent not in [arm] + meshes]
    for o in top:
        o.matrix_world = Matrix.Scale(factor, 4) @ o.matrix_world
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    for o in [arm] + meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def ground_frame(forward, up):
    """Rotation matrix whose columns are forward (made perpendicular to up), up x forward, and up."""
    z = up.normalized()
    x = (forward - z * forward.dot(z)).normalized()
    return Matrix((x, z.cross(x), z)).transposed()


def pose_to_target(arm, pose):
    """Pose the armature, parents first, so each AIM line points as on the target. Returns the largest angle
    in degrees before posing."""
    def head(n):
        return arm.pose.bones[n].head.copy()

    def target_dir(a, b):
        return (D @ (Vector(pose[b]["t"]) - Vector(pose[a]["t"]))).normalized()

    usable = [a for a, b in AIM.items() if a in arm.pose.bones and b in arm.pose.bones and a in pose and b in pose]
    aimed = [a for a in usable if a not in FEET]
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    bpy.context.view_layer.update()
    before = max(((head(AIM[a]) - head(a)).angle(target_dir(a, AIM[a])) for a in usable), default=0.0)
    order = []

    def walk(bone):
        order.append(bone.name)
        for c in bone.children:
            walk(c)

    walk(arm.data.bones["root"])
    for n in order:
        if n not in usable:
            continue
        bpy.context.view_layer.update()
        h = head(n)
        want = target_dir(n, AIM[n])
        rot = (head(AIM[n]) - h).rotation_difference(want)
        if n in FEET:
            pb = arm.pose.bones[n]
            moved = pb.matrix.to_3x3() @ arm.data.bones[n].matrix_local.to_3x3().inverted()
            heading = Vector((want.x, want.y, 0.0))
            rot = (ground_frame(heading, Vector((0, 0, 1)))
                   @ ground_frame(head(AIM[n]) - h, moved @ Vector((0, 0, 1))).transposed()).to_quaternion()
        elif n in ROLL and all(b in arm.pose.bones and b in pose for b in ROLL[n]):
            i, p = ROLL[n]
            cur = rot @ (head(p) - head(i))
            ref = target_dir(i, p)
            cur_p = (cur - want * cur.dot(want)).normalized()
            ref_p = (ref - want * ref.dot(want)).normalized()
            ang = cur_p.angle(ref_p)
            if cur_p.cross(ref_p).dot(want) < 0:
                ang = -ang
            rot = Quaternion(want, ang) @ rot
        pb = arm.pose.bones[n]
        pb.matrix = Matrix.Translation(h) @ rot.to_matrix().to_4x4() @ Matrix.Translation(-h) @ pb.matrix
    bpy.context.view_layer.update()
    after = max(((head(AIM[a]) - head(a)).angle(target_dir(a, AIM[a])) for a in aimed), default=0.0)
    return before, after


def apply_pose_as_rest(arm, meshes):
    """Bake the pose into the meshes and make it the rest pose, keeping each armature modifier's settings."""
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in meshes:
        idx, mod = next((i, m) for i, m in enumerate(o.modifiers) if m.type == "ARMATURE" and m.object == arm)
        keep = {k: getattr(mod, k) for k in ("name", "use_vertex_groups", "use_bone_envelopes",
                                               "use_deform_preserve_volume", "use_multi_modifier", "vertex_group")}
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=mod.name)
        new = o.modifiers.new(keep.pop("name"), "ARMATURE")
        new.object = arm
        for k, v in keep.items():
            setattr(new, k, v)
        bpy.ops.object.modifier_move_to_index(modifier=new.name, index=idx)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def orient_bones(arm, pose):
    """Give every bone the target has the target's orientation. Bones are disconnected first, so a parent's new
    tail never moves a child's head. The skin is bound to the rest pose, so the meshes don't move."""
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    count = 0
    for eb in arm.data.edit_bones:
        eb.use_connect = False
    for eb in arm.data.edit_bones:
        if eb.name in pose:
            length = eb.length
            m = (D @ quat_matrix(pose[eb.name]["q"]) @ D).to_4x4()
            m.translation = eb.head.copy()
            eb.matrix = m
            eb.length = length
            count += 1
    bpy.ops.object.mode_set(mode="OBJECT")
    return count


def open_edges(meshes):
    """Edges with one face: holes, through which a renderer that hides back faces (Unreal's default) shows."""
    count = 0
    for o in meshes:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        count += sum(1 for e in bm.edges if e.is_boundary)
        bm.free()
    return count


def match(context, arm, target, height_cm):
    """Run every step; return a one-line summary and a warning, empty when there is none."""
    meshes = check(arm)
    pose = load_pose(target)
    bpy.ops.object.mode_set(mode="OBJECT")
    removed = remove_extra_bones(arm, meshes, pose)
    set_centimeters(context.scene)
    scale_and_apply(arm, meshes, height_cm)
    before, after = pose_to_target(arm, pose)
    apply_pose_as_rest(arm, meshes)
    oriented = orient_bones(arm, pose)
    holes = open_edges(meshes)
    summary = ("Matched to the %s: pose off by %.1f deg before, %.1f after; %d bones oriented; %.0f cm tall; "
               "removed bones the mannequin lacks: %s."
               % (TARGETS[target], before * 57.29578, after * 57.29578, oriented, mesh_height(meshes),
                  ", ".join(removed) or "none"))
    warning = ("The mesh has %d open edges (holes): Unreal may show see-through gaps there. Two Sided in the "
               "material's Material Property Overrides hides back faces showing through, not missing geometry; "
               "for a clean mesh, regenerate it." % holes) if holes else ""
    return summary, warning


def export_fbx(arm, filepath):
    """Export the armature and its skinned meshes with the settings the bone orientation relies on."""
    meshes = skinned_meshes(arm)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    for o in [arm] + meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(filepath=filepath, use_selection=True, object_types={"ARMATURE", "MESH"},
                             add_leaf_bones=False, bake_anim=False, apply_unit_scale=True,
                             apply_scale_options="FBX_SCALE_NONE", global_scale=1.0, mesh_smooth_type="FACE",
                             primary_bone_axis="Y", secondary_bone_axis="X", armature_nodetype="NULL",
                             use_armature_deform_only=False, path_mode="AUTO")
