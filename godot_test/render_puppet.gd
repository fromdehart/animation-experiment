extends SceneTree
## Procedural Puppet Renderer — V1
##
## Character directory layout:
##   body.png / body_idle.png   — torso + legs
##   head.png / head_front.png  — head (eyes+brows may be baked in)
##   arm_l.png / arm_left.png   — left arm
##   arm_r.png / arm_right.png  — right arm
##   eyes_open.png, eyes_closed.png  (optional, skip if missing/empty)
##   brow_neutral.png / brows_neutral.png  (optional)
##   brow_raised.png, brow_furrowed.png    (optional)
##   mouth_A.png … mouth_H.png   — viseme sprites (full-canvas OR cropped)
##   rig_meta.json
##
## rig_meta.json fields:
##   canvas_w, canvas_h, center_x, neck_y, shoulder_y, torso_left, torso_right
##   eye_x, eye_y, brow_x, brow_y, mouth_x, mouth_y  (center in canvas coords)
##   full_canvas_overlays: true → mouth/eye/brow blitted at off_x,off_y like body
##
## Shot JSON:
##   character, anchor, background, emotion, gesture, camera, dialogue[]

const CANVAS_W = 1920
const CANVAS_H = 1080

const EMOTIONS = {
	"neutral":   {"brow": "neutral",   "head_tilt": 0.00,  "blink_interval": 3.5},
	"confident": {"brow": "raised",    "head_tilt": 0.05,  "blink_interval": 5.0},
	"happy":     {"brow": "raised",    "head_tilt": -0.03, "blink_interval": 2.5},
	"angry":     {"brow": "furrowed",  "head_tilt": -0.05, "blink_interval": 7.0},
	"confused":  {"brow": "raised",    "head_tilt": 0.09,  "blink_interval": 4.0},
	"sarcastic": {"brow": "raised",    "head_tilt": 0.07,  "blink_interval": 6.0},
	"sad":       {"brow": "furrowed",  "head_tilt": -0.04, "blink_interval": 2.0},
}

func _init():
	var args       = OS.get_cmdline_user_args()
	var shot_path  = args[0] if args.size() > 0 else "shots/puppet_test.json"
	var output_dir = args[1] if args.size() > 1 else "output/puppet_test"
	var fps        = int(args[2]) if args.size() > 2 else 24
	var num_frames = int(args[3]) if args.size() > 3 else -1

	DirAccess.make_dir_recursive_absolute(output_dir)

	var sf   = FileAccess.open(shot_path, FileAccess.READ)
	var shot = JSON.parse_string(sf.get_as_text()); sf.close()
	var base_dir = shot_path.get_base_dir().get_base_dir()

	var emotion_name = shot.get("emotion", "neutral")
	var emotion      = EMOTIONS.get(emotion_name, EMOTIONS["neutral"])
	var gesture      = shot.get("gesture", "idle")
	var cam_cfg      = shot.get("camera", {"zoom": 1.0, "target": "center", "move_time": 0.0})

	# ── Character assets ───────────────────────────────────────────────────
	var char_name = shot.get("character", "neighbor")
	var char_dir  = base_dir.path_join("assets/characters/%s" % char_name)

	var meta_f = FileAccess.open(char_dir.path_join("rig_meta.json"), FileAccess.READ)
	var meta   = JSON.parse_string(meta_f.get_as_text()); meta_f.close()

	var bg_img   = _load_opt(base_dir.path_join(shot.get("background", "")))
	var body_img = _load_first(char_dir, ["body.png", "body_idle.png"])
	var head_img = _load_first(char_dir, ["head_base.png", "head.png", "head_front.png"])
	var arm_l    = _load_first(char_dir, ["arm_l.png", "arm_left.png"])
	var arm_r    = _load_first(char_dir, ["arm_r.png", "arm_right.png"])

	var eye_open_img   = _load_nonempty(char_dir.path_join("eyes_open.png"))
	var eye_closed_img = _load_nonempty(char_dir.path_join("eyes_closed.png"))
	var brow_imgs      = {}
	for shape in ["neutral", "raised", "furrowed"]:
		var candidates = [
			char_dir.path_join("brow_%s.png" % shape),
			char_dir.path_join("brows_%s.png" % shape),
		]
		for p in candidates:
			var img = _load_nonempty(p)
			if img: brow_imgs[shape] = img; break

	var mouth_imgs = {}
	for shape in ["X","A","B","C","D","E","F","G","H"]:
		var img = _load_nonempty(char_dir.path_join("mouth_%s.png" % shape))
		if img: mouth_imgs[shape] = img

	var full_canvas = bool(meta.get("full_canvas_overlays", false))
	# Auto-detect: if mouth image matches canvas size, treat as full-canvas
	if mouth_imgs.size() > 0:
		var sample = mouth_imgs.values()[0]
		if sample.get_width() == int(meta["canvas_w"]) and sample.get_height() == int(meta["canvas_h"]):
			full_canvas = true

	# ── Lipsync ───────────────────────────────────────────────────────────
	var lipsync_map = {}
	var dialogue    = shot.get("dialogue", [])
	for i in range(dialogue.size()):
		var line = dialogue[i]
		if "lipsync" in line:
			var lf = FileAccess.open(base_dir.path_join(line["lipsync"]), FileAccess.READ)
			if lf:
				lipsync_map[i] = JSON.parse_string(lf.get_as_text()).get("mouthCues", [])
				lf.close()

	# ── Anchor & pivots ────────────────────────────────────────────────────
	var anchor_x = int(shot["anchor"][0]) if "anchor" in shot else CANVAS_W / 2
	var anchor_y = int(shot["anchor"][1]) if "anchor" in shot else CANVAS_H / 2

	var char_w     = int(meta["canvas_w"])
	var char_h     = int(meta["canvas_h"])
	var shoulder_y = int(meta["shoulder_y"])
	var neck_y     = int(meta["neck_y"])
	var center_x   = int(meta["center_x"])
	var torso_l    = int(meta.get("torso_left",  center_x - 60))
	var torso_r    = int(meta.get("torso_right", center_x + 60))

	# Optional per-layer offsets (for characters with separate head/body sprites)
	var head_x_off  = int(meta.get("_head_x_off", 0))
	var body_x_off  = int(meta.get("_body_x_off", 0))
	var head_h_meta = int(meta.get("_head_h", neck_y))
	var neck_ovlap  = int(meta.get("_neck_overlap", 0))
	var body_y_start = head_h_meta - neck_ovlap

	# ── Character scale ───────────────────────────────────────────────────────
	var character_scale = float(shot.get("character_scale", 1.0))
	if character_scale != 1.0:
		var sc = character_scale
		for img_s in [body_img, head_img, arm_l, arm_r]:
			if img_s and img_s.get_width() > 1:
				img_s.resize(int(img_s.get_width()*sc), int(img_s.get_height()*sc), Image.INTERPOLATE_BILINEAR)
		for key_s in mouth_imgs:
			mouth_imgs[key_s].resize(int(mouth_imgs[key_s].get_width()*sc), int(mouth_imgs[key_s].get_height()*sc), Image.INTERPOLATE_BILINEAR)
		for key_s in brow_imgs:
			brow_imgs[key_s].resize(int(brow_imgs[key_s].get_width()*sc), int(brow_imgs[key_s].get_height()*sc), Image.INTERPOLATE_BILINEAR)
		if eye_open_img:   eye_open_img.resize(int(eye_open_img.get_width()*sc),   int(eye_open_img.get_height()*sc),   Image.INTERPOLATE_BILINEAR)
		if eye_closed_img: eye_closed_img.resize(int(eye_closed_img.get_width()*sc), int(eye_closed_img.get_height()*sc), Image.INTERPOLATE_BILINEAR)
		char_w = int(char_w * sc); char_h = int(char_h * sc)
		shoulder_y = int(shoulder_y * sc); neck_y = int(neck_y * sc)
		center_x = int(center_x * sc)
		torso_l = int(torso_l * sc); torso_r = int(torso_r * sc)
		head_x_off = int(head_x_off * sc); body_x_off = int(body_x_off * sc)
		head_h_meta = int(head_h_meta * sc); neck_ovlap = int(neck_ovlap * sc)
		body_y_start = head_h_meta - neck_ovlap

	# ── Mouth scale (applied on top of character_scale) ───────────────────────
	var mouth_scale = float(shot.get("mouth_scale", meta.get("mouth_scale", 1.0)))
	if mouth_scale != 1.0:
		for key_s in mouth_imgs:
			var m = mouth_imgs[key_s]
			m.resize(int(m.get_width()*mouth_scale), int(m.get_height()*mouth_scale), Image.INTERPOLATE_BILINEAR)

	var off_x = anchor_x - char_w / 2
	var off_y = anchor_y - char_h / 2

	var head_pivot = Vector2(center_x, neck_y)

	# Overlay centers in character canvas coords (for cropped sprites)
	var mouth_cx = int(meta.get("mouth_x", center_x))
	var mouth_cy = int(meta.get("mouth_y", int(neck_y * 0.75)))
	var eye_cx   = int(meta.get("eye_x",   center_x))
	var eye_cy   = int(meta.get("eye_y",   int(neck_y * 0.50)))
	var brow_cx  = int(meta.get("brow_x",  center_x))
	var brow_cy  = int(meta.get("brow_y",  int(neck_y * 0.38)))
	if character_scale != 1.0:
		var sc = character_scale
		mouth_cx = int(mouth_cx * sc); mouth_cy = int(mouth_cy * sc)
		eye_cx = int(eye_cx * sc); eye_cy = int(eye_cy * sc)
		brow_cx = int(brow_cx * sc); brow_cy = int(brow_cy * sc)

	# ── Timeline ───────────────────────────────────────────────────────────
	if num_frames < 0:
		var last_end = 2.0
		for line in dialogue:
			var end_t = float(line.get("start", 0.0)) + float(line.get("duration", 2.5))
			if end_t > last_end: last_end = end_t
		num_frames = int(ceil((last_end + 1.5) * fps))

	# ── Camera ────────────────────────────────────────────────────────────
	var zoom_end  = float(cam_cfg.get("zoom", 1.0))
	var cam_tgt   = cam_cfg.get("target", "center")
	var cam_move  = max(float(cam_cfg.get("move_time", 0.5)), 0.01)
	var zoom_cx   = anchor_x
	var zoom_cy   = anchor_y
	if cam_tgt == "head":
		zoom_cy = off_y + neck_y / 2

	# ── Blink schedule (deterministic) ────────────────────────────────────
	var blink_iv  = float(emotion["blink_interval"])
	var blink_times = []
	var bt = blink_iv * 0.65
	while bt < float(num_frames) / fps:
		blink_times.append(bt)
		bt += blink_iv + sin(bt * 1.7) * 0.6
	var BLINK_DUR = 0.10

	var gesture_scale    = float(meta.get("gesture_scale", 1.0))
	var no_arms          = bool(meta.get("no_arms", false))
	var head_tilt_target = float(emotion["head_tilt"])
	var brow_shape       = emotion["brow"]

	print("Rendering %d frames | emotion=%s gesture=%s zoom=%.2f" % [
		num_frames, emotion_name, gesture, zoom_end])

	for frame_num in range(num_frames):
		var t = float(frame_num) / float(fps)

		# ── Idle motion ───────────────────────────────────────────────────
		var breath_y    = sin(t * 1.1) * 2.5
		var head_bob_y  = sin(t * 1.1 + 0.4) * 1.2
		var idle_drift  = sin(t * 0.38) * 0.010   # tiny head tilt sway
		var head_tilt   = head_tilt_target + idle_drift

		# ── Arms ──────────────────────────────────────────────────────────
		var idle_sway = sin(t * 0.7) * 0.035 * gesture_scale
		var r_raise = 0.0; var l_raise = 0.0
		for i in range(dialogue.size()):
			var ls   = float(dialogue[i].get("start", 0.0))
			var hold = 3.0
			var blend = smoothstep_v(t, ls, ls+0.3) - smoothstep_v(t, ls+hold, ls+hold+0.5)
			if gesture == "point_r":   r_raise += blend * -0.38 * gesture_scale
			elif gesture == "point_l": l_raise += blend * -0.38 * gesture_scale
			elif gesture == "crossed":
				r_raise += blend * -0.18 * gesture_scale
				l_raise += blend * -0.18 * gesture_scale
			else:
				if i % 2 == 0: r_raise += blend * -0.20 * gesture_scale
				else:           l_raise += blend * -0.20 * gesture_scale

		var angle_l = idle_sway + l_raise
		var angle_r = -idle_sway + r_raise

		# ── Blink ─────────────────────────────────────────────────────────
		var blinking = false
		for bt2 in blink_times:
			if t >= bt2 and t < bt2 + BLINK_DUR: blinking = true; break
		var eye_img = eye_closed_img if blinking else eye_open_img

		# ── Mouth ─────────────────────────────────────────────────────────
		var mouth_shape = get_mouth_shape(t, dialogue, lipsync_map)

		# ── Camera zoom ease-in ────────────────────────────────────────────
		var zoom_prog = clamp(t / cam_move, 0.0, 1.0)
		var zoom = lerp(1.0, zoom_end, smoothstep_v(zoom_prog, 0.0, 1.0))

		# ── Composite ─────────────────────────────────────────────────────
		var canvas = Image.create(CANVAS_W, CANVAS_H, false, Image.FORMAT_RGBA8)

		if bg_img: blit_full(canvas, bg_img, 0, 0)

		# Body layer — offset down if head/body are separate sprites
		var bx = int(off_x + body_x_off)
		var by = int(off_y + body_y_start + breath_y)
		blit_full(canvas, body_img, bx, by)
		if not no_arms:
			var ap_l     = Vector2(arm_l.get_width() * 0.5, 0.0)
			var ap_r     = Vector2(arm_r.get_width() * 0.5, 0.0)
			var arm_ox_l = off_x + torso_l - arm_l.get_width() * 0.5
			var arm_ox_r = off_x + torso_r - arm_r.get_width() * 0.5
			var arm_oy   = off_y + shoulder_y + breath_y
			rotate_blit(canvas, arm_l, ap_l, arm_ox_l, arm_oy, angle_l)
			rotate_blit(canvas, arm_r, ap_r, arm_ox_r, arm_oy, angle_r)

		# Head layer
		var hx = off_x + head_x_off
		var hy = off_y + head_bob_y
		if abs(head_tilt) > 0.002:
			rotate_blit(canvas, head_img, head_pivot, hx, hy, head_tilt)
		else:
			blit_full(canvas, head_img, int(hx), int(hy))

		# Eye / brow overlays (skip if no separate sprite available)
		if full_canvas:
			# Overlays already positioned in full-canvas coords → blit at offset
			if eye_img:
				blit_full(canvas, eye_img, int(hx), int(hy))
			if brow_shape in brow_imgs:
				blit_full(canvas, brow_imgs[brow_shape], int(hx), int(hy))
			if mouth_shape in mouth_imgs:
				blit_full(canvas, mouth_imgs[mouth_shape], int(hx), int(hy))
		else:
			# Cropped sprites: blit centered at their position within head space
			if eye_img:
				blit_full(canvas, eye_img,
					int(hx + eye_cx - eye_img.get_width()/2),
					int(hy + eye_cy - eye_img.get_height()/2))
			if brow_shape in brow_imgs:
				var bi = brow_imgs[brow_shape]
				blit_full(canvas, bi,
					int(hx + brow_cx - bi.get_width()/2),
					int(hy + brow_cy - bi.get_height()/2))
			if mouth_shape in mouth_imgs:
				var mi = mouth_imgs[mouth_shape]
				blit_full(canvas, mi,
					int(hx + mouth_cx - mi.get_width()/2),
					int(hy + mouth_cy - mi.get_height()/2))

		# ── Camera ────────────────────────────────────────────────────────
		if abs(zoom - 1.0) > 0.005:
			canvas = apply_zoom(canvas, zoom, int(zoom_cx), int(zoom_cy))

		canvas.save_png(output_dir + "/frame_%04d.png" % frame_num)
		if frame_num % fps == 0:
			print("  t=%.1fs" % t)

	print("Done. %s" % output_dir)
	quit(0)


# ── Camera ────────────────────────────────────────────────────────────────────
func apply_zoom(src: Image, zoom: float, cx: int, cy: int) -> Image:
	var cw = int(CANVAS_W / zoom); var ch = int(CANVAS_H / zoom)
	var x0 = clamp(cx - cw/2, 0, CANVAS_W - cw)
	var y0 = clamp(cy - ch/2, 0, CANVAS_H - ch)
	var region = src.get_region(Rect2i(x0, y0, cw, ch))
	region.resize(CANVAS_W, CANVAS_H, Image.INTERPOLATE_BILINEAR)
	return region


# ── Compositing ───────────────────────────────────────────────────────────────
func blit_full(canvas: Image, src: Image, dx: int, dy: int):
	var sw = src.get_width(); var sh = src.get_height()
	for y in range(sh):
		for x in range(sw):
			var px = dx + x; var py = dy + y
			if px < 0 or py < 0 or px >= CANVAS_W or py >= CANVAS_H: continue
			var s = src.get_pixel(x, y)
			if s.a < 0.004: continue
			canvas.set_pixel(px, py, alpha_blend(s, canvas.get_pixel(px, py)))


func rotate_blit(canvas: Image, img: Image, pivot: Vector2,
		ox: float, oy: float, angle: float):
	if abs(angle) < 0.001:
		blit_full(canvas, img, int(ox), int(oy)); return
	var cos_a = cos(-angle); var sin_a = sin(-angle)
	var aw = img.get_width(); var ah = img.get_height()
	var pv = Vector2(ox + pivot.x, oy + pivot.y)
	var margin = int(abs(sin(angle)) * max(aw, ah)) + 8
	var x0 = max(0, int(ox)-margin); var x1 = min(CANVAS_W, int(ox)+aw+margin)
	var y0 = max(0, int(oy)-margin); var y1 = min(CANVAS_H, int(oy)+ah+margin)
	for cy in range(y0, y1):
		for cx in range(x0, x1):
			var rx = cx - pv.x; var ry = cy - pv.y
			var sx = int(rx*cos_a - ry*sin_a + pv.x - ox)
			var sy = int(rx*sin_a + ry*cos_a + pv.y - oy)
			if sx < 0 or sy < 0 or sx >= aw or sy >= ah: continue
			var s = img.get_pixel(sx, sy)
			if s.a < 0.004: continue
			canvas.set_pixel(cx, cy, alpha_blend(s, canvas.get_pixel(cx, cy)))


func alpha_blend(src: Color, dst: Color) -> Color:
	var a = src.a + dst.a * (1.0 - src.a)
	if a < 0.0001: return Color(0,0,0,0)
	return Color(
		(src.r*src.a + dst.r*dst.a*(1.0-src.a))/a,
		(src.g*src.a + dst.g*dst.a*(1.0-src.a))/a,
		(src.b*src.a + dst.b*dst.a*(1.0-src.a))/a, a)


# ── Helpers ───────────────────────────────────────────────────────────────────
func _load_first(dir: String, names: Array) -> Image:
	for n in names:
		var p = dir.path_join(n)
		if FileAccess.file_exists(p): return Image.load_from_file(p)
	push_error("None of %s found in %s" % [names, dir])
	return Image.create(1, 1, false, Image.FORMAT_RGBA8)


func _load_opt(p: String) -> Image:
	if FileAccess.file_exists(p): return Image.load_from_file(p)
	return null


func _load_nonempty(p: String):
	if not FileAccess.file_exists(p): return null
	var img = Image.load_from_file(p)
	# Check if image has any non-transparent pixels
	for y in range(min(img.get_height(), 20)):
		for x in range(img.get_width()):
			if img.get_pixel(x, y).a > 0.01: return img
	# Sample more rows for sparse images
	for y in range(img.get_height()):
		for x in range(img.get_width()):
			if img.get_pixel(x, y).a > 0.01: return img
	return null   # fully transparent


func smoothstep_v(x: float, e0: float, e1: float) -> float:
	var t = clamp((x-e0)/(e1-e0), 0.0, 1.0)
	return t*t*(3.0-2.0*t)


func lerp(a: float, b: float, t: float) -> float:
	return a + (b-a)*t


func get_mouth_shape(t: float, dialogue: Array, lipsync_map: Dictionary) -> String:
	for i in range(dialogue.size()):
		var ls = float(dialogue[i].get("start", 0.0))
		if not (i in lipsync_map): continue
		for cue in lipsync_map[i]:
			if t >= ls+float(cue["start"]) and t < ls+float(cue["end"]):
				return cue["value"]
	return "X"
