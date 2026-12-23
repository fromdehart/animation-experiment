extends SceneTree

const CANVAS_W = 1920
const CANVAS_H = 1080

func _init():
	var args = OS.get_cmdline_user_args()
	var shot_path  = args[0] if args.size() > 0 else "shots/ep01_sc01_sh01.json"
	var output_dir = args[1] if args.size() > 1 else "output/godot_arms"
	var fps        = int(args[2]) if args.size() > 2 else 12
	var num_frames = int(args[3]) if args.size() > 3 else 300

	DirAccess.make_dir_recursive_absolute(output_dir)

	var f = FileAccess.open(shot_path, FileAccess.READ)
	var shot = JSON.parse_string(f.get_as_text())
	f.close()

	var base_dir  = shot_path.get_base_dir().get_base_dir()
	var char_data = shot["characters"][0]
	var layers    = char_data["layers"]
	var anchor    = char_data["anchor"]
	var ax = int(anchor[0])
	var ay = int(anchor[1])

	# Load lipsync
	var lipsync_map = {}
	for i in range(shot["dialogue"].size()):
		var line = shot["dialogue"][i]
		var lf = FileAccess.open(base_dir.path_join(line["lipsync"]), FileAccess.READ)
		if lf:
			lipsync_map[i] = JSON.parse_string(lf.get_as_text()).get("mouthCues", [])
			lf.close()

	# Load images
	var bg_img    = Image.load_from_file(base_dir.path_join(shot["background"]))
	var torso_img = Image.load_from_file(base_dir.path_join("assets/characters/neighbor/body_torso.png"))
	var arm_l_img = Image.load_from_file(base_dir.path_join("assets/characters/neighbor/arm_left.png"))
	var arm_r_img = Image.load_from_file(base_dir.path_join("assets/characters/neighbor/arm_right.png"))
	var head_img  = Image.load_from_file(base_dir.path_join(layers["head"]))
	var mouth_imgs = {}
	for shape in layers["mouths"]:
		mouth_imgs[shape] = Image.load_from_file(base_dir.path_join(layers["mouths"][shape]))

	# Find shoulder pivot for each arm (topmost visible pixel row, inner x)
	var arm_offset_x = ax - arm_l_img.get_width()  / 2
	var arm_offset_y = ay - arm_l_img.get_height() / 2

	var l_pivot = find_shoulder(arm_l_img, true,  arm_offset_x, arm_offset_y)
	var r_pivot = find_shoulder(arm_r_img, false, arm_offset_x, arm_offset_y)
	print("Left shoulder pivot:  ", l_pivot)
	print("Right shoulder pivot: ", r_pivot)

	print("Rendering ", num_frames, " frames...")

	for frame_num in range(num_frames):
		var t = float(frame_num) / float(fps)
		var mouth_shape = get_mouth_shape(t, shot["dialogue"], lipsync_map)

		# --- Arm animation curves ---
		# Idle sway: slow sine, small angle
		var idle_sway = sin(t * 0.8) * 0.04

		# Gesture: right arm raises during first two dialogue lines
		var r_raise = 0.0
		var l_raise = 0.0
		for i in range(shot["dialogue"].size()):
			var line_t = float(shot["dialogue"][i]["start"])
			var hold   = 3.5
			var blend  = smoothstep_val(t, line_t, line_t + 0.3) - smoothstep_val(t, line_t + hold, line_t + hold + 0.4)
			if i == 0 or i == 2:
				r_raise += blend * -0.28   # right arm forward
			if i == 1:
				l_raise += blend * -0.22   # left arm forward

		var angle_l = idle_sway + l_raise
		var angle_r = -idle_sway + r_raise

		var canvas = Image.create(CANVAS_W, CANVAS_H, false, Image.FORMAT_RGBA8)

		# Layer order: bg → left arm → right arm → torso → head → mouth
		blit_centered(canvas, bg_img, CANVAS_W / 2, CANVAS_H / 2)
		rotate_blit(canvas, arm_l_img, l_pivot, arm_offset_x, arm_offset_y, angle_l)
		rotate_blit(canvas, arm_r_img, r_pivot, arm_offset_x, arm_offset_y, angle_r)
		blit_centered(canvas, torso_img, ax, ay)
		blit_centered(canvas, head_img,  ax, ay)
		if mouth_shape in mouth_imgs and mouth_imgs[mouth_shape] != null:
			blit_centered(canvas, mouth_imgs[mouth_shape], ax, ay)

		canvas.save_png(output_dir + "/frame_%04d.png" % frame_num)
		if frame_num % fps == 0:
			print("  t=%.1fs" % t)

	print("Done.")
	quit(0)


func find_shoulder(arm: Image, is_left: bool, ox: float, oy: float) -> Vector2:
	var w = arm.get_width()
	var h = arm.get_height()
	# Scan from top down for first visible row
	for y in range(h):
		for x in range(w):
			if arm.get_pixel(x, y).a > 0.1:
				# Pivot x: inner edge (rightmost col for left arm, leftmost for right arm)
				var pivot_x_local = x
				if is_left:
					# Scan rightward to find rightmost pixel in this row
					for xx in range(w - 1, x - 1, -1):
						if arm.get_pixel(xx, y).a > 0.1:
							pivot_x_local = xx
							break
				return Vector2(ox + pivot_x_local, oy + y)
	return Vector2(ox + w / 2, oy)


func rotate_blit(canvas: Image, arm: Image, pivot: Vector2, ox: float, oy: float, angle: float):
	if abs(angle) < 0.001:
		blit_alpha(canvas, arm, int(ox), int(oy))
		return

	var cos_a = cos(-angle)
	var sin_a = sin(-angle)
	var aw = arm.get_width()
	var ah = arm.get_height()
	var margin = int(abs(sin(angle)) * max(aw, ah)) + 4
	var x0 = max(0, int(ox) - margin)
	var x1 = min(CANVAS_W, int(ox) + aw + margin)
	var y0 = max(0, int(oy) - margin)
	var y1 = min(CANVAS_H, int(oy) + ah + margin)

	for cy in range(y0, y1):
		for cx in range(x0, x1):
			var rx = cx - pivot.x
			var ry = cy - pivot.y
			var sx = rx * cos_a - ry * sin_a + pivot.x - ox
			var sy = rx * sin_a + ry * cos_a + pivot.y - oy
			var six = int(sx)
			var siy = int(sy)
			if six < 0 or siy < 0 or six >= aw or siy >= ah:
				continue
			var src = arm.get_pixel(six, siy)
			if src.a < 0.004:
				continue
			canvas.set_pixel(cx, cy, alpha_blend(src, canvas.get_pixel(cx, cy)))


func blit_centered(canvas: Image, layer: Image, cx: int, cy: int):
	blit_alpha(canvas, layer, cx - layer.get_width() / 2, cy - layer.get_height() / 2)


func blit_alpha(canvas: Image, layer: Image, dx: int, dy: int):
	var lw = layer.get_width()
	var lh = layer.get_height()
	for y in range(lh):
		for x in range(lw):
			var src = layer.get_pixel(x, y)
			if src.a < 0.004:
				continue
			var px = dx + x
			var py = dy + y
			if px < 0 or py < 0 or px >= CANVAS_W or py >= CANVAS_H:
				continue
			canvas.set_pixel(px, py, alpha_blend(src, canvas.get_pixel(px, py)))


func alpha_blend(src: Color, dst: Color) -> Color:
	var a = src.a + dst.a * (1.0 - src.a)
	if a < 0.0001:
		return Color(0, 0, 0, 0)
	return Color(
		(src.r * src.a + dst.r * dst.a * (1.0 - src.a)) / a,
		(src.g * src.a + dst.g * dst.a * (1.0 - src.a)) / a,
		(src.b * src.a + dst.b * dst.a * (1.0 - src.a)) / a,
		a
	)


func smoothstep_val(x: float, edge0: float, edge1: float) -> float:
	var t = clamp((x - edge0) / (edge1 - edge0), 0.0, 1.0)
	return t * t * (3.0 - 2.0 * t)


func get_mouth_shape(t: float, dialogue: Array, lipsync_map: Dictionary) -> String:
	for i in range(dialogue.size()):
		var line_start = float(dialogue[i]["start"])
		if not (i in lipsync_map):
			continue
		for cue in lipsync_map[i]:
			var cs = line_start + float(cue["start"])
			var ce = line_start + float(cue["end"])
			if t >= cs and t < ce:
				return cue["value"]
	return "X"
