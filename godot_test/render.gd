extends SceneTree

# Headless renderer: loads shot JSON, composites character layers,
# outputs PNG frame sequence. Run with:
#   godot --headless --script render.gd -- shot.json output_dir fps frames

const CANVAS_W = 1920
const CANVAS_H = 1080

func _init():
	var args = OS.get_cmdline_user_args()
	var shot_path  = args[0] if args.size() > 0 else "../../shots/ep01_sc01_sh01.json"
	var output_dir = args[1] if args.size() > 1 else "../../output/godot_test"
	var fps        = int(args[2]) if args.size() > 2 else 12
	var num_frames = int(args[3]) if args.size() > 3 else 36  # 3 seconds default

	print("Godot headless render")
	print("  shot:    ", shot_path)
	print("  output:  ", output_dir)
	print("  fps:     ", fps)
	print("  frames:  ", num_frames)

	DirAccess.make_dir_recursive_absolute(output_dir)

	# Derive project base dir from shot path (shot lives in <base>/shots/)
	var base_dir = shot_path.get_base_dir().get_base_dir()
	print("  base_dir: ", base_dir)

	# Load shot JSON
	var f = FileAccess.open(shot_path, FileAccess.READ)
	if not f:
		push_error("Cannot open shot: " + shot_path)
		quit(1)
		return
	var shot = JSON.parse_string(f.get_as_text())
	f.close()

	var char_data = shot["characters"][0]
	var layers    = char_data["layers"]
	var anchor    = char_data["anchor"]
	var ax        = int(anchor[0])
	var ay        = int(anchor[1])

	# Load lipsync data for all dialogue lines
	var lipsync_map = {}  # maps dialogue index -> array of {start, end, value}
	for i in range(shot["dialogue"].size()):
		var line     = shot["dialogue"][i]
		var ls_path  = base_dir.path_join(line["lipsync"])
		var lf       = FileAccess.open(ls_path, FileAccess.READ)
		if lf:
			var ls_data = JSON.parse_string(lf.get_as_text())
			lf.close()
			lipsync_map[i] = ls_data.get("mouthCues", [])

	# Load static layer images
	var bg_img    = load_png(base_dir.path_join(shot["background"]))
	var body_img  = load_png(base_dir.path_join(layers["body"]))
	var head_img  = load_png(base_dir.path_join(layers["head"]))

	# Load mouth images
	var mouth_imgs = {}
	for shape in layers["mouths"]:
		mouth_imgs[shape] = load_png(base_dir.path_join(layers["mouths"][shape]))

	print("Assets loaded. Rendering ", num_frames, " frames...")

	for frame_num in range(num_frames):
		var t = float(frame_num) / float(fps)
		var mouth_shape = get_mouth_shape(t, shot["dialogue"], lipsync_map)

		var canvas = Image.create(CANVAS_W, CANVAS_H, false, Image.FORMAT_RGBA8)

		# Composite layers: background → body → head → mouth
		blit_centered(canvas, bg_img, CANVAS_W / 2, CANVAS_H / 2)
		blit_centered(canvas, body_img, ax, ay)
		blit_centered(canvas, head_img, ax, ay)
		if mouth_shape in mouth_imgs and mouth_imgs[mouth_shape] != null:
			blit_centered(canvas, mouth_imgs[mouth_shape], ax, ay)

		var out_path = output_dir + "/frame_%04d.png" % frame_num
		canvas.save_png(out_path)

		if frame_num % fps == 0:
			print("  t=%.1fs frame %d" % [t, frame_num])

	print("Done. Frames saved to: ", output_dir)
	quit(0)


func load_png(path: String) -> Image:
	var img = Image.load_from_file(path)
	if not img:
		push_error("Failed to load: " + path)
	return img


func blit_centered(canvas: Image, layer: Image, cx: int, cy: int):
	if not layer:
		return
	var lw = layer.get_width()
	var lh = layer.get_height()
	var dx = cx - lw / 2
	var dy = cy - lh / 2
	# Blit with alpha blending
	for y in range(lh):
		for x in range(lw):
			var src = layer.get_pixel(x, y)
			if src.a < 0.004:
				continue
			var px = dx + x
			var py = dy + y
			if px < 0 or py < 0 or px >= CANVAS_W or py >= CANVAS_H:
				continue
			var dst = canvas.get_pixel(px, py)
			var out_color = src.blend(dst) if false else alpha_blend(src, dst)
			canvas.set_pixel(px, py, out_color)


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


func get_mouth_shape(t: float, dialogue: Array, lipsync_map: Dictionary) -> String:
	for i in range(dialogue.size()):
		var line       = dialogue[i]
		var line_start = float(line["start"])
		if not (i in lipsync_map):
			continue
		for cue in lipsync_map[i]:
			var cue_start = line_start + float(cue["start"])
			var cue_end   = line_start + float(cue["end"])
			if t >= cue_start and t < cue_end:
				return cue["value"]
	return "X"
