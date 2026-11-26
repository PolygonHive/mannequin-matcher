"""PolygonHive Mannequin Matcher: the side panel and its two buttons."""
import bpy
from bpy.props import EnumProperty, FloatProperty, StringProperty
from bpy_extras.io_utils import ExportHelper

from . import matcher


class POLYHIVE_OT_match(bpy.types.Operator):
    """Scale, re-pose and re-orient the selected armature to the chosen mannequin"""
    bl_idname = "polygonhive.match_mannequin"
    bl_label = "Match Mannequin"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        settings = context.scene.polygonhive_matcher
        try:
            msg, warning = matcher.match(context, context.active_object, settings.target, settings.height)
        except matcher.MatchError as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        self.report({"INFO"}, msg)
        if warning:
            self.report({"WARNING"}, warning)
        return {"FINISHED"}


class POLYHIVE_OT_export(bpy.types.Operator, ExportHelper):
    """Export the selected armature and its meshes as an FBX for Unreal"""
    bl_idname = "polygonhive.export_fbx"
    bl_label = "Export FBX"
    filename_ext = ".fbx"
    filter_glob: StringProperty(default="*.fbx", options={"HIDDEN"})

    @classmethod
    def poll(cls, context):
        return context.active_object is not None and context.active_object.type == "ARMATURE"

    def execute(self, context):
        matcher.export_fbx(context.active_object, self.filepath)
        self.report({"INFO"}, "Exported %s" % self.filepath)
        return {"FINISHED"}


class POLYHIVE_PG_settings(bpy.types.PropertyGroup):
    target: EnumProperty(name="Target", items=[(k, v, "") for k, v in matcher.TARGETS.items()], default="UE5")
    height: FloatProperty(name="Height (cm)", default=180.0, min=10.0, max=1000.0,
                          description="Character height after matching, top of the head to the soles")


class POLYHIVE_PT_panel(bpy.types.Panel):
    bl_label = "Mannequin Matcher"
    bl_idname = "POLYHIVE_PT_mannequin_matcher"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "PolygonHive"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.polygonhive_matcher
        layout.prop(settings, "target")
        layout.prop(settings, "height")
        layout.operator(POLYHIVE_OT_match.bl_idname, icon="ARMATURE_DATA")
        layout.operator(POLYHIVE_OT_export.bl_idname, icon="EXPORT")


CLASSES = (POLYHIVE_PG_settings, POLYHIVE_OT_match, POLYHIVE_OT_export, POLYHIVE_PT_panel)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.polygonhive_matcher = bpy.props.PointerProperty(type=POLYHIVE_PG_settings)


def unregister():
    del bpy.types.Scene.polygonhive_matcher
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
