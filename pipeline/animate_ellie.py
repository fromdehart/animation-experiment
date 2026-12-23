"""
Renders Ellie animation by selectively loading only essential objects,
skipping widgets/helpers/lattices/particle hair to stay within 2GB RAM.
Run: blender --background --python pipeline/animate_ellie.py
"""

import bpy
import math
import os
import subprocess

BASE       = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLEND_FILE = os.path.join(BASE, "ellie.blend")
FRAMES_DIR = os.path.join(BASE, "output", "ellie_frames")
OUTPUT_MP4 = os.path.join(BASE, "output", "ellie_animation.mp4")
os.makedirs(FRAMES_DIR, exist_ok=True)

FPS        = 24
DURATION   = 3
FRAME_END  = FPS * DURATION

# ── Selective load ────────────────────────────────────────────────────────────
# Start empty — don't load the full file, only what we need
bpy.ops.wm.read_factory_settings(use_empty=True)

SKIP_PREFIXES = ("WGT-", "LTC-", "META-")
SKIP_TOKENS   = ("helper", "deformer", "scalp", "groom_base", "proxy",
                 "strap_cap", "strap_end", "strap_slide",
                 "zipper_lower_deformer", "zipper_upper_deformer",
                 "zipper_combined_deformer", "eyelash_deform",
                 "eyelash_helper", "weight_paint")

def should_load(name):
    for p in SKIP_PREFIXES:
        if name.startswith(p):
            return False
    low = name.lower()
    for t in SKIP_TOKENS:
        if t in low:
            return False
    return True

print("Loading selective objects from ellie.blend...")
with bpy.data.libraries.load(BLEND_FILE, link=False) as (src, dst):
    dst.objects   = [n for n in src.objects   if should_load(n)]
    dst.materials = list(src.materials)
    dst.actions   = [n for n in src.actions
                     if n in ("pose_wave", "face_default", "face_excited")]

loaded = [o for o in dst.objects if o is not None]
print(f"  Loaded {len(loaded)} objects (skipped heavy helpers/widgets)")

scene = bpy.context.scene
scene.frame_start = 1
scene.frame_end   = FRAME_END

for obj in loaded:
    scene.collection.objects.link(obj)

# ── Apply wave pose ───────────────────────────────────────────────────────────
rig = bpy.data.objects.get("RIG-Ellie")
wave = bpy.data.actions.get("pose_wave")
if rig and wave:
    if not rig.animation_data:
        rig.animation_data_create()
    rig.animation_data.action = wave
    print("Applied pose_wave")
else:
    print(f"  Warning: rig={rig is not None}  wave={wave is not None}")

# ── Camera ────────────────────────────────────────────────────────────────────
cam = bpy.data.objects.get("LGT-Camera")
if cam is None:
    for obj in loaded:
        if obj.type == "CAMERA":
            cam = obj
            break
scene.camera = cam
print(f"Camera: {cam.name if cam else 'none'}")

# Track-to target at chest height
target = bpy.data.objects.new("CameraTarget", None)
target.location = (0, 0, 1.0)
scene.collection.objects.link(target)

for c in cam.constraints:
    cam.constraints.remove(c)
track = cam.constraints.new("TRACK_TO")
track.target     = target
track.track_axis = "TRACK_NEGATIVE_Z"
track.up_axis    = "UP_Y"

# Clear existing cam location animation
if cam.animation_data and cam.animation_data.action:
    act = cam.animation_data.action
    for fc in [fc for fc in act.fcurves if fc.data_path == "location"]:
        act.fcurves.remove(fc)

if not cam.animation_data:
    cam.animation_data_create()
if cam.animation_data.action is None:
    cam.animation_data.action = bpy.data.actions.new("CamArc")

# 60-degree arc around character
RADIUS = math.sqrt(2.3**2 + 2.67**2)
start_angle = math.atan2(-2.3, 2.67)

for frame, angle, height in [
    (1,          start_angle,                           1.55),
    (FRAME_END // 2, start_angle + math.radians(30),   1.33),
    (FRAME_END,  start_angle + math.radians(60),        1.15),
]:
    cam.location = (RADIUS * math.sin(angle),
                    -RADIUS * math.cos(angle),
                    height)
    cam.keyframe_insert(data_path="location", frame=frame)

for fc in cam.animation_data.action.fcurves:
    if fc.data_path == "location":
        for kp in fc.keyframe_points:
            kp.interpolation     = "BEZIER"
            kp.handle_left_type  = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"

# ── Render settings ───────────────────────────────────────────────────────────
scene.render.engine                     = "BLENDER_WORKBENCH"
scene.display.shading.light             = "STUDIO"
scene.display.shading.color_type        = "TEXTURE"
scene.display.shading.show_shadows      = True
scene.render.resolution_x               = 320
scene.render.resolution_y               = 180
scene.render.image_settings.file_format = "PNG"

# ── Render frame by frame ─────────────────────────────────────────────────────
frame_to_render = int(os.environ.get("RENDER_FRAME", "1"))
scene.frame_set(frame_to_render)
scene.render.filepath = os.path.join(FRAMES_DIR, f"frame_{frame_to_render:04d}.png")

print(f"Rendering frame {frame_to_render} / {FRAME_END}...")
bpy.ops.render.render(write_still=True)
print(f"Saved: {scene.render.filepath}")
