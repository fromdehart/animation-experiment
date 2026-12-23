"""
Blender headless test script.
Run with: blender --background --python pipeline/blender_test.py

Creates a simple scene (plane + camera + light), renders a single frame,
and saves it to output/blender_test.png.
"""

import bpy
import os

output_path = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "output", "blender_test.png"
)
os.makedirs(os.path.dirname(output_path), exist_ok=True)

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# Ground plane
bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, 0))
plane = bpy.context.active_object
mat = bpy.data.materials.new("Ground")
mat.diffuse_color = (0.6, 0.6, 0.55, 1.0)
plane.data.materials.append(mat)

# Simple cube (stand-in character block)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))
cube = bpy.context.active_object
mat2 = bpy.data.materials.new("Character")
mat2.diffuse_color = (0.25, 0.38, 0.55, 1.0)
cube.data.materials.append(mat2)

# Camera
bpy.ops.object.camera_add(location=(0, -4, 2))
cam = bpy.context.active_object
cam.rotation_euler = (1.1, 0, 0)
bpy.context.scene.camera = cam

# Sun light
bpy.ops.object.light_add(type="SUN", location=(2, -2, 4))
sun = bpy.context.active_object
sun.data.energy = 3.0

# Render settings
scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.color_type = "MATERIAL"
scene.render.resolution_x = 960
scene.render.resolution_y = 540
scene.render.filepath = output_path
scene.render.image_settings.file_format = "PNG"

print(f"\nRendering to: {output_path}")
bpy.ops.render.render(write_still=True)
print("Done.")
