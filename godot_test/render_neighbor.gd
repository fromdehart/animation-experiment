extends SceneTree
## Renders the neighbor_adult character with procedural arm animation and lip sync.
## Usage:
##   godot --headless --script render_neighbor.gd -- <shot.json> <output_dir> <fps> <frames>

const CANVAS_W = 1920
const CANVAS_H = 1080

func _init():
	var args      = OS.get_cmdline_user_args()
	var shot_path  = args[0] if args.size() > 0 else "shots/ep01_sc01_sh01.json"
	var output_dir = args[1] if args.size() > 1 else "output/neighbor_adult"
	var fps        = int(args[2]) if args.size() > 2 else 12
	var num_frames = int(args[3]) if args.size() > 3 else 300

	DirAccess.make_dir_recursive_absolute(output_dir)

	var f    = FileAccess.open(shot_path, FileAccess.READ)
	var shot = JSON.parse_string(f.get_as_text()); f.close()
	var base_dir = shot_path.get_base_dir().get_base_dir()

	# Load lipsync
	var lipsync_map = {}
	for i in range(shot["dialogue"].size()):
		var line = shot["dialogue"][i]
		var lf   = FileAccess.open(base_dir.path_join(line["lipsync"]), FileAccess.READ)
		if lf:
			lipsync_map[i] = JSON.parse_string(lf.get_as_text()).get("mouthCues", [])
			lf.close()

	# Load rig metadata
	var meta_f = FileAccess.open(base_dir.path_join("assets/characters/neighbor_adult/rig_meta.json"), FileAccess.READ)
	var meta   = JSON.parse_string(meta_f.get_as_text()); meta_f.close()

	var char_w      = int(meta["canvas_w"])
	var char_h      = int(meta["canvas_h"])
	var shoulder_y  = int(meta["shoulder_y"])
	var cx          = int(meta["center_x"])
	var torso_left  = int(meta["torso_left"])
	var torso_right = int(meta["torso_right"])

	# Shoulder pivot positions in character canvas space
	var l_pivot = Vector2(torso_left,  shoulder_y)   # left arm pivot (screen left)
	var r_pivot = Vector2(torso_right, shoulder_y)   # right arm pivot (screen right)

	# Where the character is anchored on the 1920x1080 canvas
	var anchor_x = shot["characters"][0]["anchor"][0]
	var anchor_y = shot["characters"][0]["anchor"][1]

	# Character canvas offset (top-left of char_w x char_h on the 1920x1080 canvas)
	var off_x = anchor_x - char_w / 2
	var off_y = anchor_y - char_h / 2

	# Load images
	var char_dir = base_dir.path_join("assets/characters/neighbor_adult")
	var bg_img   = Image.load_from_file(base_dir.path_join(shot["background"]))
	var body_img = Image.load_from_file(char_dir.path_join("body.png"))
	var head_img = Image.load_from_file(char_dir.path_join("head.png"))
	var arm_l_img = Image.load_from_file(char_dir.path_join("arm_l.png"))
	var arm_r_img = Image.load_from_file(char_dir.path_join("arm_r.png"))

	# Mouth shapes (fall back to neighbor if neighbor_adult has none)
	var mouth_imgs = {}
	var mouth_src = shot["characters"][0]["layers"]["mouths"]
	for shape in mouth_src:
		var p = base_dir.path_join(mouth_src[shape])
		if FileAccess.file_exists(p):
			mouth_imgs[shape] = Image.load_from_file(p)

	print("Assets loaded. Rendering %d frames..." % num_frames)

	for frame_num in range(num_frames):
		var t    = float(frame_num) / float(fps)
		var mouth_shape = get_mouth_shape(t, shot["dialogue"], lipsync_map)

		# Arm animation
		var idle     = sin(t * 0.7) * 0.035
		var r_raise  = 0.0; var l_raise = 0.0
		for i in range(shot["dialogue"].size()):
			var ls = float(shot["dialogue"][i]["start"])
			var hold = 3.5
			var blend = smoothstep_v(t, ls, ls+0.3) - smoothstep_v(t, ls+hold, ls+hold+0.4)
			if i == 0 or i == 2: r_raise += blend * -0.30
			if i == 1:           l_raise += blend * -0.22

		var angle_l = idle + l_raise
		var angle_r = -idle + r_raise

		var canvas = Image.create(CANVAS_W, CANVAS_H, false, Image.FORMAT_RGBA8)

		# Composite: bg → left arm → right arm → body → head → mouth
		blit_full(canvas, bg_img, 0, 0)
		rotate_blit(canvas, arm_l_img, l_pivot, off_x, off_y, angle_l)
		rotate_blit(canvas, arm_r_img, r_pivot, off_x, off_y, angle_r)
		blit_full(canvas, body_img, off_x, off_y)
		blit_full(canvas, head_img, off_x, off_y)
		if mouth_shape in mouth_imgs:
			blit_centered(canvas, mouth_imgs[mouth_shape], anchor_x, anchor_y)

		canvas.save_png(output_dir + "/frame_%04d.png" % frame_num)
		if frame_num % fps == 0:
			print("  t=%.1fs" % t)

	print("Done.")
	quit(0)


func blit_full(canvas: Image, src: Image, dx: int, dy: int):
	var sw = src.get_width(); var sh = src.get_height()
	for y in range(sh):
		for x in range(sw):
			var px = dx + x; var py = dy + y
			if px < 0 or py < 0 or px >= CANVAS_W or py >= CANVAS_H: continue
			var s = src.get_pixel(x, y)
			if s.a < 0.004: continue
			canvas.set_pixel(px, py, alpha_blend(s, canvas.get_pixel(px, py)))


func blit_centered(canvas: Image, src: Image, cx: int, cy: int):
	blit_full(canvas, src, cx - src.get_width()/2, cy - src.get_height()/2)


func rotate_blit(canvas: Image, arm: Image, pivot: Vector2, ox: float, oy: float, angle: float):
	if abs(angle) < 0.001:
		blit_full(canvas, arm, int(ox), int(oy))
		return
	var cos_a = cos(-angle); var sin_a = sin(-angle)
	var aw = arm.get_width(); var ah = arm.get_height()
	var pv = Vector2(ox + pivot.x, oy + pivot.y)
	var margin = int(abs(sin(angle)) * max(aw, ah)) + 6
	var x0 = max(0, int(ox) - margin); var x1 = min(CANVAS_W, int(ox) + aw + margin)
	var y0 = max(0, int(oy) - margin); var y1 = min(CANVAS_H, int(oy) + ah + margin)
	for cy in range(y0, y1):
		for cx in range(x0, x1):
			var rx = cx - pv.x; var ry = cy - pv.y
			var sx = int(rx * cos_a - ry * sin_a + pv.x - ox)
			var sy = int(rx * sin_a + ry * cos_a + pv.y - oy)
			if sx < 0 or sy < 0 or sx >= aw or sy >= ah: continue
			var src = arm.get_pixel(sx, sy)
			if src.a < 0.004: continue
			canvas.set_pixel(cx, cy, alpha_blend(src, canvas.get_pixel(cx, cy)))


func alpha_blend(src: Color, dst: Color) -> Color:
	var a = src.a + dst.a * (1.0 - src.a)
	if a < 0.0001: return Color(0,0,0,0)
	return Color(
		(src.r*src.a + dst.r*dst.a*(1.0-src.a))/a,
		(src.g*src.a + dst.g*dst.a*(1.0-src.a))/a,
		(src.b*src.a + dst.b*dst.a*(1.0-src.a))/a, a)


func smoothstep_v(x: float, e0: float, e1: float) -> float:
	var t = clamp((x-e0)/(e1-e0), 0.0, 1.0)
	return t*t*(3.0-2.0*t)


func get_mouth_shape(t: float, dialogue: Array, lipsync_map: Dictionary) -> String:
	for i in range(dialogue.size()):
		var ls = float(dialogue[i]["start"])
		if not (i in lipsync_map): continue
		for cue in lipsync_map[i]:
			if t >= ls+float(cue["start"]) and t < ls+float(cue["end"]):
				return cue["value"]
	return "X"
