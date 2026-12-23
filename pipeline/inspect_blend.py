"""
Inspect a .blend file and report its contents.
Run: blender --background ellie.blend --python pipeline/inspect_blend.py
"""
import bpy

scene = bpy.context.scene
print("\n=== SCENE ===")
print(f"  Name: {scene.name}")
print(f"  Frame range: {scene.frame_start} - {scene.frame_end} @ {scene.render.fps}fps")

print("\n=== OBJECTS ===")
for obj in bpy.data.objects:
    extras = ""
    if obj.type == "ARMATURE":
        bones = list(obj.data.bones)
        extras = f" | {len(bones)} bones: {[b.name for b in bones[:8]]}"
    if obj.type == "MESH":
        extras = f" | verts:{len(obj.data.vertices)} faces:{len(obj.data.polygons)}"
    print(f"  [{obj.type:12}] {obj.name}{extras}")

print("\n=== MATERIALS ===")
for mat in bpy.data.materials:
    print(f"  {mat.name}")

print("\n=== ACTIONS (animations) ===")
for action in bpy.data.actions:
    print(f"  {action.name} | frames {action.frame_range[0]:.0f}-{action.frame_range[1]:.0f} | {len(action.fcurves)} fcurves")

print("\n=== CAMERAS ===")
for obj in bpy.data.objects:
    if obj.type == "CAMERA":
        print(f"  {obj.name} at {tuple(round(v,2) for v in obj.location)}")

print("\n=== COLLECTIONS ===")
for col in bpy.data.collections:
    print(f"  {col.name}: {[o.name for o in col.objects]}")
