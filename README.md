# PolygonHive Mannequin Matcher

A Blender extension that makes a character rigged with UE5 Mannequin bone names fit the UE5 or UEFN mannequin in
Unreal: the mannequin's animations, retargeter, sockets and hand IK then work on it unchanged. Made for Tripo's
"UE5 Mannequin" auto-rig; any rig with those bone names works.

One click does all of this:

1. Removes the bones the mannequin lacks, moving their skin weights to the nearest parent it has. (Unreal adds a
   mesh's unknown bones to the mannequin's Skeleton on import, which changes the Skeleton and every animation on it.)
2. Switches the scene to centimeters (unit scale 0.01), so the FBX carries scale 1 on every bone.
3. Scales the character to the height you set.
4. Poses the spine, neck, arms, hands, fingers, thumbs and legs to the mannequin's reference pose, and makes that
   the rest pose. The skin follows. The feet keep their soles as they came in and only turn to the mannequin's
   heading, so they don't roll onto an edge when the legs move.
5. Gives every bone the mannequin has the mannequin's orientation. The skin doesn't move.

## Install

Blender 4.2 or later: Edit > Preferences > Get Extensions > the menu at the top right > Install from Disk, then
pick `polygonhive_mannequin_matcher-<version>.zip`.

## Use

1. Import the character's FBX into Blender.
2. Select its armature.
3. In the 3D view, open the side panel (N) > **PolygonHive** tab.
4. Pick the **Target**: UE5 Mannequin (Manny / Quinn) or UEFN Mannequin.
5. Set **Height (cm)**, top of the head to the soles.
6. Click **Match Mannequin**. The status bar reports the pose difference before and after, the bones oriented, the
   height and any bones removed.
7. Click **Export FBX** and save the file. Use this button rather than File > Export: the bone orientation relies
   on its settings.

In Unreal, import the FBX as a skeletal mesh with **Skeleton** set to the mannequin's Skeleton (`SK_Mannequin` or
`SK_UEFN_Mannequin`) and import scale 1. Then use it wherever that mannequin's mesh goes, for example in a copy of
the mannequin's character Blueprint with the mesh swapped.

## Limits

- The bone names must be the UE5 Mannequin's (`root`, `pelvis`, `spine_01`, `hand_r`, ...).
- Shape keys can't follow a new rest pose: Match refuses a mesh that has them.
- Only meshes with an Armature modifier on the selected armature are matched and exported.
- A mesh with holes (open edges) can show see-through gaps in Unreal. Match warns with the count. Two Sided under
  the material instance's Material Property Overrides helps where back faces show through, not where geometry is
  missing; for those, regenerate the mesh.
- The UEFN target keeps your character's own proportions only through a retargeter. A copy-pose setup gives it the
  UEFN mannequin's bone lengths.

## How it works

Unreal's axes are Blender's with Y flipped (D). The FBX export (primary bone axis Y, secondary X, no leaf bones)
turns a Blender bone frame F into the Unreal rotation D F D, so a bone takes the mannequin's rotation U with
F = D U D. The pose step turns each bone, parents first, so the line to its child points as on the mannequin; the
hands also roll so the line from the index to the pinky knuckle matches.

## Development

- `polygonhive_mannequin_matcher/`: the extension (`__init__.py` the panel, `matcher.py` the steps, `poses.json`
  the mannequins' reference poses in Unreal space).
- `tools/dump_reference_pose.py`: dumps a mannequin's reference pose from the Unreal Editor, for `poses.json`.
- `tools/run_match.py`: runs Match and Export FBX on an FBX in Blender's background mode, without installing:

  ```powershell
  & "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup --python tools\run_match.py -- in.fbx out.fbx UE5 180
  ```

- Build the zip:

  ```powershell
  & "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --factory-startup --command extension build --source-dir polygonhive_mannequin_matcher --output-dir dist
  ```

## License

GPL-3.0-or-later.
