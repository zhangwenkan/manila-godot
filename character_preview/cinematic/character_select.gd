extends Control

signal character_confirmed(character_id: String, display_name: String)
signal closed

const TILE = preload("res://character_preview/cinematic/roster_tile.gd")
const SHADE = preload("res://character_preview/cinematic/selection_backdrop.gdshader")
const MOVE_SOUND = preload("res://character_preview/cinematic/audio/roster_move.wav")
const LOCK_SOUND = preload("res://character_preview/cinematic/audio/roster_lock.wav")
const ROSTER := [
	{"id":"Jack", "country":"美国", "title_at":3.05, "title":preload("res://character_preview/cinematic/titles/jack.webp"), "name":"杰克", "role":"COWBOY", "color":Color("#ff771d"), "photo":preload("res://character_preview/cinematic/media/jack.webp"), "film":preload("res://character_preview/cinematic/media/jack_intro.ogv"), "ending":preload("res://character_preview/cinematic/media/jack_end.webp")},
	{"id":"Carmen", "country":"西班牙", "title_at":3.98, "title":preload("res://character_preview/cinematic/titles/carmen.webp"), "name":"卡门", "role":"CAPTAIN", "color":Color("#d9a0a6"), "photo":preload("res://character_preview/cinematic/media/carmen.webp"), "film":preload("res://character_preview/cinematic/media/carmen_intro.ogv"), "ending":preload("res://character_preview/cinematic/media/carmen_end.webp")},
	{"id":"Lakan Bautista", "country":"菲律宾", "title_at":3.68, "title":preload("res://character_preview/cinematic/titles/lakan.webp"), "name":"拉坎·巴蒂斯塔", "tile_name":"拉坎", "tile_id":"Lakan", "role":"MERCHANT", "color":Color("#d9bd91"), "photo":preload("res://character_preview/cinematic/media/lakan.webp"), "film":preload("res://character_preview/cinematic/media/lakan_intro.ogv"), "ending":preload("res://character_preview/cinematic/media/lakan_end.webp")},
	{"id":"Li Yunlong", "country":"中国", "title_at":2.08, "title":preload("res://character_preview/cinematic/titles/li.webp"), "name":"李云龙", "role":"GENERAL", "color":Color("#7d8e9c"), "photo":preload("res://character_preview/cinematic/media/li.webp"), "film":preload("res://character_preview/cinematic/media/li_intro.ogv"), "ending":preload("res://character_preview/cinematic/media/li_end.webp")},
	{"id":"Izefia", "country":"坦桑尼亚", "title_at":2.53, "title":preload("res://character_preview/cinematic/titles/izefia.webp"), "name":"伊泽菲亚", "role":"MUSICIAN", "color":Color("#a3c9b6"), "photo":preload("res://character_preview/cinematic/media/izefia.webp"), "film":preload("res://character_preview/cinematic/media/izefia_intro.ogv"), "ending":preload("res://character_preview/cinematic/media/izefia_end.webp")},
	{"id":"Kage", "country":"日本", "title_at":3.02, "title":preload("res://character_preview/cinematic/titles/kage.webp"), "name":"影", "role":"NINJA", "color":Color("#303133"), "photo":preload("res://character_preview/cinematic/media/kage.webp"), "film":preload("res://character_preview/cinematic/media/kage_intro.ogv"), "ending":preload("res://character_preview/cinematic/media/kage_end.webp")},
]
const CREAM := Color("#fff3d5")
const INK := Color("#241a18")
const JACK := 0

var selected_index := JACK
var choice_buttons: Array[Button] = []
var confirm_button: Button
var _poster: TextureRect
var _video: VideoStreamPlayer
var _body: TextureRect
var _screen_shade: ColorRect
var _shade: ShaderMaterial
var _art: Control
var _title: TextureRect
var _title_home := Vector2.ZERO
var _display: FontVariation
var _bold: SystemFont
var _unit := 1.0
var _compact := false
var _exiting := false
var _strip := Rect2()
var _move_sound: AudioStreamPlayer
var _lock_sound: AudioStreamPlayer


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	mouse_filter = Control.MOUSE_FILTER_STOP
	clip_contents = true
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	_move_sound = _sound_player("RosterMove",MOVE_SOUND,-5.0,3)
	_lock_sound = _sound_player("RosterLock",LOCK_SOUND,-3.0,1)
	_bold = SystemFont.new()
	_bold.font_names = PackedStringArray(["Bahnschrift","Barlow","Arial","Microsoft YaHei","Noto Sans CJK SC","Noto Sans"])
	_bold.font_weight = 700
	var condensed := SystemFont.new()
	condensed.font_names = PackedStringArray(["Impact","Barlow Condensed","Arial Narrow","Noto Sans"])
	condensed.font_weight = 900
	_display = FontVariation.new()
	_display.base_font = condensed
	_display.variation_transform = Transform2D(Vector2(1,0), Vector2(-.10,1), Vector2.ZERO)
	_poster = _texture("ClosingFrame", null)
	_poster.stretch_mode = TextureRect.STRETCH_SCALE
	_video = VideoStreamPlayer.new()
	_video.name = "CharacterIntro"
	_video.expand = true
	_video.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_video.finished.connect(_on_video_finished)
	add_child(_video)
	_screen_shade = ColorRect.new()
	_screen_shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_shade = ShaderMaterial.new()
	_shade.shader = SHADE
	_screen_shade.material = _shade
	add_child(_screen_shade)
	_body = _texture("CharacterPortrait", null)
	_art = Control.new()
	_art.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_art.draw.connect(_draw_chrome)
	add_child(_art)
	_title = _texture("CharacterTitle", null)
	_title.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	for i in ROSTER.size():
		var tile := TILE.new()
		tile.name = "Choose" + str(ROSTER[i].id).replace(" ","")
		var entry: Dictionary = ROSTER[i]
		tile.setup(entry.get("tile_id",entry.id), entry.get("tile_name",entry.name), entry.photo, entry.color, _bold)
		tile.accessibility_name = "%s · %s · %s · %s" % [entry.name,entry.id,entry.role,entry.country]
		tile.pressed.connect(_choose.bind(i))
		add_child(tile)
		choice_buttons.append(tile)
	confirm_button = _control("ConfirmCharacter","LOCK IN · 确认角色",_confirm)
	confirm_button.draw.connect(_draw_button.bind(confirm_button))
	for i in choice_buttons.size():
		choice_buttons[i].focus_neighbor_left = choice_buttons[i].get_path_to(choice_buttons[wrapi(i-1,0,ROSTER.size())])
		choice_buttons[i].focus_neighbor_right = choice_buttons[i].get_path_to(choice_buttons[(i+1)%ROSTER.size()])
	resized.connect(_layout)
	visibility_changed.connect(_visibility)
	_layout()
	_select(JACK, false)


func _texture(node_name: String, source: Texture2D) -> TextureRect:
	var node := TextureRect.new()
	node.name = node_name
	node.texture = source
	node.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	node.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(node)
	return node


func _sound_player(node_name: String, source: AudioStream, gain: float, voices: int) -> AudioStreamPlayer:
	var player := AudioStreamPlayer.new()
	player.name = node_name
	player.stream = source
	player.volume_db = gain
	player.max_polyphony = voices
	player.process_mode = Node.PROCESS_MODE_ALWAYS
	add_child(player)
	return player


func _control(node_name: String, caption: String, action: Callable) -> Button:
	var b := Button.new()
	b.name = node_name
	b.tooltip_text = caption
	b.accessibility_name = caption
	b.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	for state in ["normal","hover","pressed","hover_pressed","focus"]:
		b.add_theme_stylebox_override(state,StyleBoxEmpty.new())
	b.pressed.connect(action)
	b.mouse_entered.connect(b.queue_redraw)
	b.mouse_exited.connect(b.queue_redraw)
	b.focus_entered.connect(b.queue_redraw)
	b.focus_exited.connect(b.queue_redraw)
	add_child(b)
	return b


func _place(c: Control, rect: Rect2) -> void:
	c.position = rect.position
	c.size = rect.size


func _layout() -> void:
	if not is_instance_valid(confirm_button) or size.x < 2 or size.y < 2:
		return
	var w := size.x
	var h := size.y
	_compact = w < h*1.12
	_unit = minf(w/475.0,h/760.0) if _compact else minf(w/1440.0,h/810.0)
	var u := _unit
	var m := (21.0 if _compact else 54.0)*u
	var film_rect := Rect2(Vector2.ZERO,size)
	_place(_poster,film_rect)
	_place(_video,film_rect)
	_place(_screen_shade,Rect2(Vector2.ZERO,size))
	_place(_art,Rect2(Vector2.ZERO,size))
	_shade.set_shader_parameter("compact",_compact)
	_shade.set_shader_parameter("film_bottom",1.0)
	var face_size := (minf(w*.94,h*.67) if _compact else minf(w*.54,h*.88))
	var face_right := w+(face_size*.015 if _compact else -m*.55)
	var face_bottom := h*.62 if _compact else h
	_place(_body,Rect2(Vector2(face_right-face_size,face_bottom-face_size),Vector2.ONE*face_size))
	var gap := 2.0*u
	var tile_w := (w-2*m-5*gap)/6.0 if _compact else minf(104*u,(w-2*m-284*u-5*gap)/6.0)
	var tile_h := (84.0 if _compact else 122.0)*u
	# Interleave only the empty corners of these slanted cards, preserving their size.
	var stride := tile_w+gap-6.0*u
	var base := h-(94.0 if _compact else 28.0)*u
	_strip = Rect2(m,base-tile_h,tile_w+stride*5,tile_h)
	for i in choice_buttons.size():
		_place(choice_buttons[i],Rect2(_strip.position+Vector2(i*stride,0),Vector2(tile_w,tile_h)))
	var confirm_w := (178.0 if _compact else 189.0)*u
	var confirm_h := (47.0 if _compact else 59.0)*u
	var confirm_y := h-64*u if _compact else base-confirm_h
	_place(confirm_button,Rect2(w-m-confirm_w,confirm_y,confirm_w,confirm_h))
	var title_w := minf(w - 2*m, 590*u) if _compact else minf(w*.439, 634*u)
	var title_size := Vector2(title_w, title_w * 366.0 / 704.0)
	var title_y := minf(h*.285, _strip.position.y-25*u-title_size.y)
	if _compact:
		title_y = minf(h*.77, _strip.position.y-28*u) - title_size.y
	_title_home = Vector2(m, title_y)
	_title.size = title_size
	_set_title_reveal(_title.modulate.a)
	_art.queue_redraw()
	confirm_button.queue_redraw()


func open(character_id: String = "") -> void:
	_exiting = false
	_move_sound.stop()
	_lock_sound.stop()
	show()
	var index := JACK
	for i in ROSTER.size():
		if ROSTER[i].id == character_id:
			index = i
			break
	_select(index,true)


func _choose(index: int) -> void:
	if _exiting or not is_visible_in_tree() or index == selected_index:
		return
	_select(index,true)
	_move_sound.play()


func _select(index: int, animate: bool) -> void:
	var direction := signi(index-selected_index)
	if absi(index-selected_index) == ROSTER.size()-1:
		direction = -direction
	selected_index = index
	for tile in choice_buttons:
		tile.modulate = Color.WHITE
	confirm_button.modulate = Color.WHITE
	_layout()
	var entry: Dictionary = ROSTER[index]
	_title.texture = entry.title
	_title.accessibility_name = choice_buttons[index].accessibility_name
	var has_intro := entry.has("film")
	_video.stop()
	_video.hide()
	_video.stream = entry.get("film")
	_poster.texture = entry.get("ending")
	_poster.visible = has_intro
	_body.visible = not has_intro
	_body.texture = entry.photo
	_shade.set_shader_parameter("accent",entry.color)
	_shade.set_shader_parameter("static_portrait",not has_intro)
	_shade.set_shader_parameter("jack_showcase",index == JACK)
	for i in choice_buttons.size():
		choice_buttons[i].set_selected(i==index,animate,direction)
	if has_intro and is_visible_in_tree():
		_play()
	else:
		_set_title_reveal(1.0)
		set_process(false)
	_art.queue_redraw()
	confirm_button.queue_redraw()


func _set_title_reveal(amount: float) -> void:
	_title.modulate.a = amount
	_title.visible = amount > 0.0
	_title.position = _title_home - Vector2((1.0-amount)*18.0*_unit, 0.0)


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO,size),INK)


func _play() -> void:
	if _video.stream == null or not is_visible_in_tree():
		return
	_video.stop()
	_video.volume_db = 0.0
	_video.play()
	_video.show()
	_set_title_reveal(0.0)
	if selected_index == JACK:
		_shade.set_shader_parameter("jack_focus",0.0)
	set_process(true)


func _on_video_finished() -> void:
	_video.hide()
	_set_title_reveal(1.0)
	if selected_index == JACK:
		_shade.set_shader_parameter("jack_focus",1.0)
	set_process(false)


func _visibility() -> void:
	if not is_visible_in_tree():
		_move_sound.stop()
		_video.stop()
		_video.hide()
		set_process(false)


func _confirm() -> void:
	if _exiting:
		return
	_exiting = true
	_move_sound.stop()
	_lock_sound.play()
	var entry: Dictionary = ROSTER[selected_index]
	character_confirmed.emit(entry.id,entry.name)
	_dismiss(entry.id)


func _dismiss(confirmed_id: String) -> void:
	if get_tree().current_scene == self:
		if not confirmed_id.is_empty():
			get_tree().set_meta("cinematic_start_character",confirmed_id)
		# Keep the one-shot alive if this page is ever used as a scene itself.
		_lock_sound.reparent(get_tree().root)
		_lock_sound.finished.connect(_lock_sound.queue_free,CONNECT_ONE_SHOT)
		get_tree().change_scene_to_file.call_deferred("res://demo/tropical_harbor_3d/fleet_harbor.tscn")
	else:
		hide()
		closed.emit()


func _input(event: InputEvent) -> void:
	if not is_visible_in_tree() or _exiting or not event.is_pressed() or event.is_echo():
		return
	var step := 0
	if event.is_action_pressed("ui_left"):
		step = -1
	elif event.is_action_pressed("ui_right"):
		step = 1
	if step != 0:
		var i := wrapi(selected_index+step,0,ROSTER.size())
		_choose(i)
		choice_buttons[i].grab_focus()
	elif event.is_action_pressed("ui_cancel"):
		# This page requires a confirmed choice; consume cancellation.
		get_viewport().set_input_as_handled()
		return
	elif event.is_action_pressed("ui_accept"):
		var focus := get_viewport().gui_get_focus_owner()
		if focus in choice_buttons and choice_buttons.find(focus) != selected_index:
			_choose(choice_buttons.find(focus))
		else:
			_confirm()
	else:
		return
	get_viewport().set_input_as_handled()


func _draw_chrome() -> void:
	var u := _unit
	if selected_index == JACK:
		if not _compact:
			var line_y := _strip.position.y-39*u
			_art.draw_string(_bold,Vector2(_strip.position.x,line_y),"选择你的角色",HORIZONTAL_ALIGNMENT_LEFT,-1,roundi(13*u),Color("d7b18c"))
			_art.draw_line(Vector2(_strip.position.x+111*u,line_y-5*u),Vector2(_strip.end.x,line_y-5*u),Color(1,.76,.48,.20),u,true)
		return
	var bar_y := _strip.position.y-(12 if _compact else 18)*u
	_art.draw_line(Vector2(_strip.position.x,bar_y),Vector2(size.x-_strip.position.x,bar_y),Color(1,.93,.83,.32),maxf(1,u))
	_art.draw_line(Vector2(_strip.position.x,bar_y),Vector2(_strip.position.x+44*u,bar_y),ROSTER[selected_index].color,3*u,true)


func _draw_button(b: Button) -> void:
	var u := _unit
	var hot := b.is_hovered() or b.has_focus()
	var accent: Color = ROSTER[selected_index].color
	var mid := b.size*.5
	if b == confirm_button:
		var x := b.size.x
		var y := b.size.y
		var p := PackedVector2Array([Vector2(8*u,0),Vector2(x,0),Vector2(x-8*u,y),Vector2(0,y)])
		b.draw_set_transform(Vector2(1,4)*u)
		b.draw_colored_polygon(p,INK)
		b.draw_set_transform(Vector2.ZERO)
		b.draw_colored_polygon(p,accent.lightened(.17) if hot else accent)
		b.draw_polyline(PackedVector2Array([p[0],p[1],p[2],p[3],p[0]]),CREAM if hot else INK,2*u,true)
		var fs := maxi(16,roundi(31*u))
		var text_width := maxf(1.0,x-88*u)
		while _display.get_string_size("LOCK IN",HORIZONTAL_ALIGNMENT_LEFT,-1,fs).x > text_width and fs > 1:
			fs -= 1
		var type_color := CREAM if accent.srgb_to_linear().get_luminance()<.21 else INK
		b.draw_string(_display,Vector2(22*u,mid.y+(_display.get_ascent(fs)-_display.get_descent(fs))*.5),"LOCK IN",HORIZONTAL_ALIGNMENT_LEFT,-1,fs,type_color)
		b.draw_line(Vector2(x-54*u,mid.y),Vector2(x-30*u,mid.y),type_color,3*u,true)
		b.draw_polyline(PackedVector2Array([Vector2(x-40*u,mid.y-8*u),Vector2(x-30*u,mid.y),Vector2(x-40*u,mid.y+8*u)]),type_color,3*u,true)
		return


func _process(_delta: float) -> void:
	if not _video.is_playing():
		_on_video_finished()
		return
	var time := _video.stream_position
	var beat: float = ROSTER[selected_index].title_at
	var amount := smoothstep(beat, beat+.22, time)
	if amount != _title.modulate.a:
		_set_title_reveal(amount)
	if selected_index == JACK:
		_shade.set_shader_parameter("jack_focus",smoothstep(2.65,4.15,time))
		if time < 4.15:
			return
	if amount >= 1.0:
		set_process(false)
