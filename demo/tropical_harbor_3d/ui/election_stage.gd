extends SubViewport

const CARD = preload("res://demo/tropical_harbor_3d/assets/auction/cargo_card.glb")
const CARGO_SELECTORS = preload("res://demo/tropical_harbor_3d/assets/auction/cargo_selectors.glb")
const CARGO_MARKERS := ["Jade", "Silk", "Ginseng", "Nutmeg"]
const CARGO_SELECTION_BORDER = preload("res://demo/tropical_harbor_3d/assets/auction/cargo_selection_border.png")
const CARGO_SELECTION_EMISSION = preload("res://demo/tropical_harbor_3d/assets/auction/cargo_selection_border_emission.png")
const CARGO_SELECTION_GLOW = preload("res://demo/tropical_harbor_3d/assets/auction/cargo_selection_glow.png")
const CARGO_SELECTION_CORNERS = preload("res://demo/tropical_harbor_3d/assets/auction/cargo_selection_corners.png")
const SUBMIT_SELECTION_BORDER = preload("res://demo/tropical_harbor_3d/assets/auction/submit_selection_border.png")
const SUBMIT_SELECTION_EMISSION = preload("res://demo/tropical_harbor_3d/assets/auction/submit_selection_border_emission.png")
const PAPER_CARD = preload("res://demo/tropical_harbor_3d/assets/auction/playing_card.glb")
const COIN = preload("res://demo/tropical_harbor_3d/assets/auction/playing_coin.glb")
const BALLOT_BOX = preload("res://demo/tropical_harbor_3d/assets/auction/ballot_box.glb")
const NOTICE_BOARD = preload("res://demo/tropical_harbor_3d/assets/auction/election_notice_board.glb")
const RAISED_TEXT = preload("res://demo/tropical_harbor_3d/ui/election_raised_text.gd")
const COUNT_RAIL = preload("res://demo/tropical_harbor_3d/assets/auction/count_rail.glb")
const COUNT_SLIDER = preload("res://demo/tropical_harbor_3d/assets/auction/count_slider.glb")
const COUNT_CELL = preload("res://demo/tropical_harbor_3d/assets/auction/count_cell.glb")
const COUNT_MARKS = preload("res://demo/tropical_harbor_3d/assets/auction/count_marks.glb")
const SUBMIT_CONTROL = preload("res://demo/tropical_harbor_3d/assets/auction/submit_control.glb")
const CONTEST_TOKEN = preload("res://demo/tropical_harbor_3d/assets/auction/contest_token.glb")
const OFFICE_SEAL = preload("res://demo/tropical_harbor_3d/assets/auction/office_seal.glb")
const PROP_SOUNDS := {
	"detent":preload("res://demo/tropical_harbor_3d/assets/auction/election_detent.wav"),
	"count_tick":preload("res://demo/tropical_harbor_3d/assets/auction/election_detent.wav"),
	"count_settle":preload("res://demo/tropical_harbor_3d/assets/auction/election_detent.wav"),
	"count_stop":preload("res://demo/tropical_harbor_3d/assets/auction/election_latch.wav"),
	"paper":preload("res://demo/tropical_harbor_3d/assets/auction/election_paper.wav"),
	"latch":preload("res://demo/tropical_harbor_3d/assets/auction/election_latch.wav"),
	"token":preload("res://demo/tropical_harbor_3d/assets/auction/election_token.wav")
}
const ATLAS = preload("res://demo/tropical_harbor_3d/assets/auction/cargo_card_print.png")
const CARD_NORMAL = preload("res://demo/tropical_harbor_3d/assets/auction/cargo_card_normal.png")
const CARGO_FRONTS := ["CardJadeFront", "CardSilkFront", "CardGinsengFront", "CardNutmegFront"]
const WOOD = preload("res://demo/tropical_harbor_3d/materials/election_wood.gdshader")
const SEA = preload("res://demo/tropical_harbor_3d/materials/election_sea.gdshader")
const DECK_LIFE = preload("res://demo/tropical_harbor_3d/environment/deck_life.gd")
const PROP_OUTLINE = preload("res://demo/tropical_harbor_3d/materials/election_prop_outline.gdshader")
const SEATING = preload("res://demo/tropical_harbor_3d/fleet/deck_seating.gd")
const WOOD_COLORS := {
	"deck": ["9a7963","b8987f"], "deck2": ["a8886f","c4a68b"],
	"deck3": ["937560","b28f76"], "oak": ["81533b","b28055"],
	"oak2": ["936545","c39264"], "timber": ["61422f","876345"],
	"stave": ["80573c","aa7950"]
}
const TABLE_WOOD_COLORS := {
	"oak": ["9f8068","c2a389"], "oak2": ["a98a70","ccab8d"]
}

const BOAT = preload("res://demo/tropical_harbor_3d/assets/reference/boat.glb")
const CARGO_MODELS := [
	preload("res://demo/tropical_harbor_3d/assets/reference/cargo_jade.glb"),
	preload("res://demo/tropical_harbor_3d/assets/reference/cargo_silk.glb"),
	preload("res://demo/tropical_harbor_3d/assets/reference/cargo_ginseng.glb"),
	preload("res://demo/tropical_harbor_3d/assets/reference/cargo_nutmeg.glb")
]
const TABLE_CAMERA := Vector3(.08,5.65,4.0)
const TABLE_LOOK := Vector3(0,1.24,-.10)
const TABLE_FOV := 41.0
const BOARD_SIZE := Vector2(1600,900)
const PLAYER_CAMERA := Vector3(.05,4.65,2.65)
const PLAYER_LOOK := Vector3(0,1.12,.24)
const PLAYER_FOV := 42.0
const INSPECTION_MIN_PITCH := 5.0*PI/180.0
const INSPECTION_MAX_PITCH := 85.0*PI/180.0
const INSPECTION_MIN_DISTANCE := 3.0
const INSPECTION_MAX_DISTANCE := 24.0
const BOX_POSITION := Vector3(0,1.107,-.70)
const CLAIM_POSITION := BOX_POSITION + Vector3(0,.48,.025)
const COUNT_POSITION := Vector3(0,1.107,.67)
const SUBMIT_POSITION := Vector3(.94,1.105,.34)
const SUBMIT_TRAVEL := .045
const COUNT_HALF_WIDTH := .81
const COUNT_TRACK_Y := .0208
const COUNT_TRACK_Z := -.035
const COUNT_INPUT_Y := .0786
const COUNT_HYSTERESIS := .06
const COUNT_SETTLE_TIME := .11
const COUNT_HANDLE_PIVOT := Vector3(0,.0205,.029)
const SLOT_ROTATION := Vector3(PI*.5,0,0)
const CARD_BOUNDS := AABB(Vector3(-.12,-.012,-.18),Vector3(.24,.024,.36))
const HAND_TILT := .68
const HAND_SCALE := 1.8
const HAND_FAN_ORIGIN := Vector3(0,1.37,1.35)
const CHIP_TABLE_Y := 1.105
const CHIP_STACK_STEP := .0355
const CHIPS_PER_STACK := 4
const SPENT_CHIP_STACKS := [Vector3(-.59,CHIP_TABLE_Y,-.33),Vector3(-.80,CHIP_TABLE_Y,-.31),Vector3(-.70,CHIP_TABLE_Y,-.53)]

signal contact(pitch: float)
signal prop_sound(kind: String, position_: Vector3)

@onready var camera: Camera3D = $Camera
var look_target := Vector3(0,1.30,0)
var camera_tween: Tween
var pieces := Node3D.new()
var choices := Node3D.new()
var hands_root := Node3D.new()
var spent_chips_root := Node3D.new()
var character_ids: Array[String] = []
var character_seats := {}
var character_nodes := {}
var card_nodes: Array = []
var chip_nodes: Array = []
var cargo_cards: Array[Node3D] = []
var boats: Array[Node3D] = []
var claim_card: Node3D
var seal: Node3D
var tally: Node3D
var claim_label: RAISED_TEXT
var targets := {}
var hover_id := ""
var action_time := 0.0
var seen_deal := -1
var seen_phase := -1
var seen_claimant := -1
var seen_count := 0
var reveal_started := false
var reveal_count_shown := false
var loss_shown := false
var winner_shown := false
var intro_finished := false
var motion_enabled := true
var player_focused := false
var inspection_active := false
var inspection_pivot := Vector3.ZERO
var inspection_yaw := 0.0
var inspection_pitch := 0.0
var inspection_distance := 0.0
var peek_open := false
var hand_turn := Vector2i(-1,-1)
var english := false
var selected_cargo := -1
var cargo_edges: Array[Decal] = []
var cargo_glows: Array[Decal] = []
var selection_corners: Decal
var selection_flash := 0.0
var submit_edge: Decal
var selected_count := 1
var drag_id := ""
var current_game
var ballot_box: Node3D
var box_flap: Node3D
var box_latch: Node3D
var count_marks: Array[Node3D] = []
var count_cells: Array[MeshInstance3D] = []
var count_empty_material: StandardMaterial3D
var display_emblem: Node3D
var notice_board: Node3D
var notice_heading: RAISED_TEXT
var notice_primary: RAISED_TEXT
var notice_secondary: RAISED_TEXT
var submit_control: Node3D
var submit_top: Node3D
var submit_top_rest := Vector3.ZERO
var submit_wax: MeshInstance3D
var submit_wax_bounds := AABB()
var submit_press_amount := 0.0
var submit_enabled := false
var submit_pressed := false
var submit_pulse := 0.0
var claim_in_flight := false
var pending_claim_position := Vector3.ZERO
var pending_claim_rotation := Vector3.ZERO
var pending_claim_scale := Vector3.ONE*1.65
var count_tween: Tween
var count_dragging := false
var count_handle: Node3D
var count_handle_rest := Transform3D.IDENTITY
var count_angle := 0.0
var count_drag_speed := 0.0
var count_last_pointer_x := 0.0
var count_last_input_usec := 0
var count_sound_after_usec := 0
var count_end_side := 0
var prop_players := {}
var latch_pull := 0.0
var latch_drag_origin := Vector2.ZERO
var environment_life: DECK_LIFE


func _ready() -> void:
	add_child(pieces)
	pieces.add_child(hands_root)
	pieces.add_child(spent_chips_root)
	pieces.add_child(choices)
	_create_notice_board()
	for kind in PROP_SOUNDS:
		var player:=AudioStreamPlayer3D.new()
		pieces.add_child(player)
		player.stream=PROP_SOUNDS[kind]
		player.unit_size=4.0
		player.volume_db=-10 if kind=="paper" else -14
		player.max_polyphony=2
		prop_players[kind]=player
	prop_sound.connect(_play_prop_sound)
	_restore_materials()
	environment_life = DECK_LIFE.new()
	environment_life.name = "DeckLife"
	add_child(environment_life)
	environment_life.setup(self)
	camera.position = Vector3(1.7,3.3,7.4)
	camera.look_at(look_target)
	_move_camera(TABLE_CAMERA,TABLE_LOOK,TABLE_FOV,1.65)
	camera_tween.tween_callback(func(): intro_finished = true)


func configure(players: Array) -> void:
	for actor_node in character_nodes.values():
		remove_child(actor_node)
		actor_node.queue_free()
	character_nodes.clear()
	character_ids.clear()
	card_nodes.clear()
	chip_nodes.clear()
	character_seats = SEATING.assign(players)
	for player in players.slice(0, SEATING.MAX_PLAYERS):
		character_ids.append(player.character_id)
		card_nodes.append([])
		chip_nodes.append([])
		# Paths are strings: absent characters never become scene dependencies.
		var model := load(SEATING.model_path(player.character_id)) as PackedScene
		var actor_node := model.instantiate() as Node3D
		actor_node.name = SEATING.MODELS[player.character_id].node
		actor_node.transform = SEATING.pose(player.character_id, character_seats[player.character_id])
		add_child(actor_node)
		character_nodes[player.character_id] = actor_node


func seat_position(actor: int) -> Vector3:
	return SEATING.position_for(character_ids[actor], character_seats[character_ids[actor]])


func head_position(actor: int) -> Vector3:
	return seat_position(actor) + Vector3(0,2.28,0)


func _hand_scale(actor: int) -> float:
	return 1.15 if actor == 0 else .82


func hand_position(actor: int, index: int, count := 3) -> Vector3:
	if actor == 0:
		return Vector3((index-(count-1)*.5)*.23,1.111+index*.012,1.33)
	var direction: Vector3 = seat_position(actor).normalized()
	var tangent := Vector3(direction.z,0,-direction.x)
	var center: Vector3 = {
		"left_far": Vector3(-1.15, 0, -.65), "left_near": Vector3(-1.15, 0, .30),
		"right_far": Vector3(.90, 0, -1.02), "right_near": Vector3(1.15, 0, -.28)
	}.get(character_seats[character_ids[actor]], direction * 1.10)
	if character_ids[actor] == "Carmen":
		center += tangent * .38
	if character_ids[actor] == "Li Yunlong":
		if character_seats[character_ids[actor]] == "left_near":
			center = center.rotated(Vector3.UP, SEATING.LI_LEFT_NEAR_TURN)
		# Keep the card row clear of his fitted palms. Chips follow this center.
		var clearance: Vector2 = {
			"left_far": Vector2(.18, -.02), "left_near": Vector2(.06, -.06),
			"right_far": Vector2(.20, -.10)
		}.get(character_seats[character_ids[actor]], Vector2.ZERO)
		center += -direction * clearance.x + tangent * clearance.y
	if character_ids[actor] == "Lakan Bautista" and character_seats[character_ids[actor]] == "left_far":
		center = center.rotated(Vector3.UP, SEATING.LAKAN_LEFT_FAR_TURN)
	return center + tangent * ((index - (count - 1) * .5) * .15) + Vector3(0, 1.111 + index * .012, 0)


func cargo_position(slot: int) -> Vector3:
	return Vector3((slot-1.5)*.36,1.107,.29)


func boat_position(slot: int, progress: int) -> Vector3:
	return Vector3((slot-1)*.52,1.20,.91-progress*.15)


func project(point: Vector3) -> Vector2:
	return camera.unproject_position(point)*BOARD_SIZE/Vector2(size)


func table_point(screen: Vector2, height := 1.2) -> Vector3:
	var pixel := screen*Vector2(size)/BOARD_SIZE
	var origin := camera.project_ray_origin(pixel)
	var direction := camera.project_ray_normal(pixel)
	if absf(direction.y)<.001:
		return Vector3.ZERO
	return origin + direction*((height-origin.y)/direction.y)


func is_moving() -> bool:
	return action_time>0 or (camera_tween!=null and camera_tween.is_running())


func begin_inspection() -> bool:
	if inspection_active:
		return true
	if not intro_finished or is_moving() or not drag_id.is_empty():
		return false
	var offset:=camera.position-look_target
	var distance:=offset.length()
	if not offset.is_finite() or distance<.001:
		return false
	inspection_pivot=look_target
	inspection_distance=distance
	inspection_yaw=atan2(offset.x,offset.z)
	inspection_pitch=atan2(offset.y,Vector2(offset.x,offset.z).length())
	# Capture the current view without changing its position, target or lens.
	inspection_active=true
	hover("")
	return true


func orbit_inspection(orbit_delta: Vector2, zoom_delta: float) -> void:
	if not inspection_active or not orbit_delta.is_finite() or not is_finite(zoom_delta):
		return
	inspection_yaw=wrapf(inspection_yaw+wrapf(orbit_delta.x,-PI,PI),-PI,PI)
	inspection_pitch=clampf(inspection_pitch+orbit_delta.y,INSPECTION_MIN_PITCH,INSPECTION_MAX_PITCH)
	inspection_distance=clampf(inspection_distance*exp(-clampf(zoom_delta,-20.0,20.0)),INSPECTION_MIN_DISTANCE,INSPECTION_MAX_DISTANCE)
	var horizontal:=cos(inspection_pitch)*inspection_distance
	camera.position=inspection_pivot+Vector3(sin(inspection_yaw)*horizontal,sin(inspection_pitch)*inspection_distance,cos(inspection_yaw)*horizontal)
	look_target=inspection_pivot
	camera.look_at(look_target)


func end_inspection() -> void:
	if not inspection_active:
		return
	inspection_active=false
	hover("")
	player_focused=action_time<=0 and _wants_player_focus()
	if player_focused:
		_move_camera(PLAYER_CAMERA,PLAYER_LOOK,PLAYER_FOV,.35)
	else:
		_move_camera(TABLE_CAMERA,TABLE_LOOK,TABLE_FOV,.35)


func _wants_player_focus() -> bool:
	if current_game==null:
		return false
	if current_game.phase in [current_game.Phase.AWARDED,current_game.Phase.STOCK,current_game.Phase.MANIFEST]:
		return current_game.leader==0
	return current_game.can_act(0)


func _move_camera(position_: Vector3, target: Vector3, fov: float, seconds: float) -> void:
	if inspection_active:
		return
	if camera_tween!=null:
		camera_tween.kill()
	camera_tween=create_tween().set_parallel(true).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	camera_tween.tween_property(camera,"position",position_,seconds)
	camera_tween.tween_property(self,"look_target",target,seconds)
	camera_tween.tween_property(camera,"fov",fov,seconds)
	camera_tween.chain()


func show_overview() -> void:
	if inspection_active:
		return
	player_focused=false
	_move_camera(TABLE_CAMERA,TABLE_LOOK,TABLE_FOV,.65)


func _update_turn_camera() -> void:
	if inspection_active or not motion_enabled or not intro_finished or current_game==null or is_moving() or not drag_id.is_empty() or count_dragging:
		return
	var needs_focus:=_wants_player_focus()
	if needs_focus==player_focused:
		return
	if needs_focus:
		player_focused=true
		hover("")
		_move_camera(PLAYER_CAMERA,PLAYER_LOOK,PLAYER_FOV,.65)
	else:
		show_overview()


func _process(delta: float) -> void:
	action_time=maxf(0,action_time-delta)
	_update_count_handle(delta)
	_update_submit_control(delta)
	_update_cargo_feedback(delta)
	_update_turn_camera()
	_update_turn_hand()
	camera.look_at(look_target)


func _update_turn_hand() -> void:
	if inspection_active or current_game==null or not intro_finished or is_moving() or not drag_id.is_empty():
		return
	if not current_game.can_act(0) or (motion_enabled and not player_focused):
		return
	var turn:=Vector2i(current_game.deal_number,current_game.claim_count)
	if turn!=hand_turn:
		hand_turn=turn
		peek(true)


func _play_prop_sound(kind: String, position_: Vector3) -> void:
	var player: AudioStreamPlayer3D=prop_players[kind]
	player.position=position_
	player.pitch_scale=1.0+randf_range(-.035,.035)
	match kind:
		"count_tick":
			player.volume_db=-21+minf(absf(count_drag_speed),3.0)
			player.pitch_scale+=minf(absf(count_drag_speed)*.025,.10)
		"count_settle":
			player.volume_db=-17
			player.pitch_scale*=.72
		"count_stop":
			player.volume_db=-22
			player.pitch_scale*=.85
	player.play()


func _label(parent: Node3D, caption: String, position_: Vector3, px := 40, color := Color("ead3a2")) -> Label3D:
	var label:=Label3D.new()
	parent.add_child(label)
	label.text=caption
	label.position=position_
	label.rotation.x=-PI*.5
	label.pixel_size=.002
	label.font_size=px
	label.modulate=color
	label.outline_size=0
	label.shaded=true
	label.no_depth_test=false
	return label


func _create_notice_board() -> void:
	notice_board=NOTICE_BOARD.instantiate()
	notice_board.name="ElectionNoticeBoard"
	pieces.add_child(notice_board)
	notice_board.position=Vector3(2.1,-.014,-2.3)
	notice_board.rotation_degrees.y=-22
	var pane: MeshInstance3D=notice_board.find_child("ClearNoticePane",true,false)
	pane.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var surface: Node3D=notice_board.find_child("BoardSurface",true,false)
	notice_heading=_raised_label(surface,Vector3(0,.28,.001),32,Color("423326"))
	notice_heading.name="NoticeHeading"
	notice_primary=_raised_label(surface,Vector3(0,.015,.001),52,Color("30271f"))
	notice_primary.name="NoticePrimary"
	notice_secondary=_raised_label(surface,Vector3(0,-.25,.001),38,Color("4b392b"))
	notice_secondary.name="NoticeSecondary"


func _raised_label(parent: Node3D, position_: Vector3, px: int, color_: Color) -> RAISED_TEXT:
	var label:=RAISED_TEXT.new()
	parent.add_child(label)
	label.position=position_
	label.font_size=px
	label.color=color_
	return label


func _notice_actor(game, actor: int) -> String:
	var id: String=game.fleet.players[actor].character_id
	return id.get_slice(" ",0) if english else {"Jack":"杰克","Carmen":"卡门","Lakan Bautista":"拉坎","Li Yunlong":"李云龙","Izefia":"伊泽菲亚","Kage":"影"}.get(id,id)


func _notice_cargo(game, id: String) -> String:
	return id.capitalize() if english else game.fleet.CARGO[id].label


func _set_notice_line(label: RAISED_TEXT, caption: String) -> void:
	label.text=caption


func _update_notice(game) -> void:
	var voyage: int=game.fleet.voyage+(0 if game.phase==game.Phase.CLOSED else 1)
	var heading: String=("VOYAGE %d" if english else "第 %d 航次")%voyage
	var primary: String=""
	var secondary: String=""
	match game.phase:
		game.Phase.BIDDING:
			heading+=(" · DEAL %d" if english else " · 第 %d 轮")%game.deal_number
			if game.claimant<0:
				primary="Election begins" if english else "局长竞选开始"
				secondary=("%s's turn" if english else "轮到%s")%_notice_actor(game,game.turn)
			else:
				var cargo:=_notice_cargo(game,game.CARGOS[game.claim_cargo])
				if reveal_count_shown:
					primary=("Found %s × %d" if english else "实有%s × %d")%[cargo,game.actual_count]
					secondary=("%s loses one chip" if english else "%s交出一枚筹码")%_notice_actor(game,game.loser)
				elif game.revealing:
					primary=("%s challenges" if english else "%s发起查验")%_notice_actor(game,game.challenger)
					secondary="%s · %s × %d"%[_notice_actor(game,game.claimant),cargo,game.claim_count]
				else:
					primary="%s · %s × %d"%[_notice_actor(game,game.claimant),cargo,game.claim_count]
					secondary=("%s's turn" if english else "轮到%s")%_notice_actor(game,game.turn)
		game.Phase.AWARDED:
			heading+=" · ELECTED" if english else " · 竞选结果"
			primary=("%s takes office" if english else "%s当选局长")%_notice_actor(game,game.leader)
			secondary=("Office fee · %d G" if english else "任职费 · %d 金")%game.price
		game.Phase.STOCK:
			heading+=" · SHARES" if english else " · 买股"
			primary=("%s selects a share" if english else "%s挑选股券")%_notice_actor(game,game.leader)
		game.Phase.MANIFEST:
			heading+=" · LOADING" if english else " · 装船"
			primary=" · ".join([_notice_cargo(game,game.goods[0]),_notice_cargo(game,game.goods[1]),_notice_cargo(game,game.goods[2])])
			secondary=("Starts · %d · %d · %d" if english else "起点 · %d · %d · %d")%game.starts
		game.Phase.CLOSED:
			heading+=" · DEPARTURE" if english else " · 开航"
			primary="Three ships set sail" if english else "三船启航"
			secondary=" · ".join([_notice_cargo(game,game.goods[0]),_notice_cargo(game,game.goods[1]),_notice_cargo(game,game.goods[2])])
	_set_notice_line(notice_heading,heading)
	_set_notice_line(notice_primary,primary)
	_set_notice_line(notice_secondary,secondary)


func _make_card(value: int) -> Node3D:
	var card: Node3D=CARD.instantiate()
	var back: Node3D=card.get_node("CardBack")
	if back is MeshInstance3D:
		(back as MeshInstance3D).material_override=_card_material(4)
	_set_value(card,value)
	return card


func _card_material(value: int) -> StandardMaterial3D:
	var material:=StandardMaterial3D.new()
	material.albedo_texture=ATLAS
	material.uv1_scale=Vector3(.2,1,1)
	material.uv1_offset=Vector3(float(clampi(value,0,4))*.2,0,0)
	material.roughness=.57
	material.metallic_specular=.3
	material.normal_enabled=true
	material.normal_texture=CARD_NORMAL
	material.normal_scale=.24
	material.texture_filter=BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	return material


func _set_value(card: Node3D, value: int) -> void:
	var front: MeshInstance3D=card.get_node("CardFace")
	var back_top: Node3D=card.get_node_or_null("CardBackTop")
	var face_value:=clampi(value,0,4)
	var show_back: bool=face_value==4 and back_top != null
	var show_cargo_front:=false
	for cargo in CARGO_FRONTS.size():
		var cargo_front: Node3D=card.get_node_or_null(CARGO_FRONTS[cargo])
		if cargo_front != null:
			cargo_front.visible=face_value==cargo
			show_cargo_front=show_cargo_front or cargo_front.visible
	front.material_override=_card_material(value)
	front.visible=not show_back and not show_cargo_front
	if back_top != null:
		back_top.visible=show_back


func _set_card_tint(card: Node3D, tint: Color) -> void:
	card.get_node("CardFace").material_override.albedo_color=tint
	for front_name in CARGO_FRONTS:
		var cargo_front: Node3D=card.get_node_or_null(front_name)
		if cargo_front==null:
			continue
		for design: MeshInstance3D in cargo_front.get_children():
			for surface in design.mesh.get_surface_count():
				var original: BaseMaterial3D=design.mesh.surface_get_material(surface)
				var material: BaseMaterial3D=design.get_surface_override_material(surface)
				if material==null:
					material=original.duplicate()
					design.set_surface_override_material(surface,material)
				material.albedo_color=original.albedo_color*tint


func _paper() -> Node3D:
	var card: Node3D=PAPER_CARD.instantiate()
	var material:=StandardMaterial3D.new()
	material.albedo_color=Color("d7c49c")
	material.roughness=.94
	card.get_node("CardFace").material_override=material
	return card


func _register(id: String, node: Node3D, bounds: AABB = CARD_BOUNDS) -> void:
	targets[id]={"node":node,"bounds":bounds,"rest":node.position,"rotation":node.rotation,"tween":null}


func target_point(id: String) -> Vector2:
	if not targets.has(id):
		return Vector2(-1000,-1000)
	if id in ["Challenge","Claim"]:
		return project(targets[id].node.to_global(targets[id].bounds.get_center()))
	return project(targets[id].node.global_position)


func pick(screen: Vector2) -> String:
	var pixel:=screen*Vector2(size)/BOARD_SIZE
	var origin:=camera.project_ray_origin(pixel)
	var direction:=camera.project_ray_normal(pixel)
	var nearest:=INF
	var selected:=""
	for id in targets:
		var entry: Dictionary=targets[id]
		var node: Node3D=entry.node
		if not node.is_visible_in_tree():
			continue
		var inverse:=node.global_transform.affine_inverse()
		var local_origin:=inverse*origin
		var local_direction:=inverse.basis*direction
		var hit=entry.bounds.intersects_ray(local_origin,local_direction)
		if hit is Vector3:
			var distance:=origin.distance_to(node.global_transform*hit)
			if distance<nearest:
				nearest=distance
				selected=id
	return selected


func hover(id: String) -> void:
	if id.begins_with("Hand") and targets.has(id):
		var card: Node3D=targets[id].node
		if card.has_meta("peek_tween") and card.get_meta("peek_tween").is_running():
			id=""
	if id==hover_id:
		return
	for key in [hover_id,id]:
		if key.begins_with("Hand") and targets.has(key):
			var hand: Node3D=targets[key].node
			if hand.has_meta("hand_hover_tween"):
				hand.get_meta("hand_hover_tween").kill()
			if not peek_open or (hand.has_meta("peek_tween") and hand.get_meta("peek_tween").is_running()):
				continue
			var hand_destination:=_hand_fan_position(int(key.trim_prefix("Hand")))
			if key==id:
				hand_destination+=Basis(Vector3.RIGHT,HAND_TILT)*Vector3(0,0,-.045)
			var hand_tween:=create_tween().bind_node(hand)
			hand_tween.tween_property(hand,"position",hand_destination,.13).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
			hand.set_meta("hand_hover_tween",hand_tween)
			continue
		if not targets.has(key) or not (key.begins_with("Cargo") or key.begins_with("Stock") or key=="Seal"):
			continue
		var entry: Dictionary=targets[key]
		if key.begins_with("Cargo") and seen_phase==0:
			continue
		if entry.tween!=null:
			entry.tween.kill()
		var raised: bool=key==id
		var position_: Vector3=entry.rest
		position_.y+=.045 if raised else 0.0
		entry.tween=create_tween().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
		entry.tween.tween_property(entry.node,"position",position_,.13)
	hover_id=id
	if is_instance_valid(box_latch) and not reveal_started:
		box_latch.rotation.x=-.18 if id=="Challenge" else 0.0


func _clear_choices() -> void:
	end_count_drag(true)
	cancel_submit_press()
	submit_control=null
	submit_top=null
	submit_wax=null
	submit_enabled=false
	submit_edge=null
	selection_corners=null
	selection_flash=0.0
	cargo_edges.clear()
	cargo_glows.clear()
	hover_id=""
	drag_id=""
	for entry in targets.values():
		if entry.tween!=null:
			entry.tween.kill()
	targets.clear()
	for child in choices.get_children():
		choices.remove_child(child)
		child.queue_free()
	cargo_cards.clear()
	boats.clear()
	claim_card=null
	claim_label=null
	seal=null
	tally=null
	count_handle=null
	ballot_box=null
	box_flap=null
	box_latch=null
	count_marks.clear()
	count_cells.clear()
	count_empty_material=null
	display_emblem=null
	claim_in_flight=false
	reveal_count_shown=false
	latch_pull=0.0
	latch_drag_origin=Vector2.ZERO
	if count_tween!=null:
		count_tween.kill()
		count_tween=null


func _travel(card: Node3D, destination: Vector3, rotation_: Vector3, seconds := .52, delay_ := 0.0, lift := .24) -> void:
	var origin: Array[Vector3]=[card.position,card.rotation]
	var tween:=create_tween().bind_node(card)
	tween.tween_interval(delay_)
	tween.tween_callback(func():
		origin[0]=card.position
		origin[1]=card.rotation)
	tween.tween_method(func(t: float):
		card.position=origin[0].lerp(destination,t)+Vector3(0,sin(t*PI)*lift,0)
		card.rotation=origin[1].lerp(rotation_,t),0.0,1.0,seconds).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	tween.tween_callback(func(): contact.emit(.9+randf()*.14))
	action_time=maxf(action_time,delay_+seconds+.06)


func _flip(card: Node3D, value: int, delay_: float) -> void:
	var tween:=create_tween().bind_node(card)
	tween.tween_interval(delay_)
	tween.tween_property(card,"position:y",card.position.y+.14,.16).set_trans(Tween.TRANS_SINE)
	tween.parallel().tween_property(card,"rotation:z",PI*.5,.16)
	tween.tween_callback(_set_value.bind(card,value))
	tween.tween_property(card,"rotation:z",0.0,.20).set_trans(Tween.TRANS_SINE)
	tween.parallel().tween_property(card,"position:y",card.position.y,.20)
	tween.tween_callback(func(): prop_sound.emit("paper",card.position))
	action_time=maxf(action_time,delay_+.42)


func _deal_hands(game) -> void:
	peek_open=false
	hand_turn=Vector2i(-1,-1)
	_stop_hand_tweens()
	for child in hands_root.get_children():
		hands_root.remove_child(child)
		child.queue_free()
	for row in card_nodes:
		row.clear()
	for row in chip_nodes:
		row.clear()
	for actor in game.hands.size():
		var direction: Vector3=seat_position(actor).normalized()
		for index in game.hands[actor].size():
			var card:=_make_card(game.hands[actor][index] if actor==0 else 4)
			hands_root.add_child(card)
			var destination:=hand_position(actor,index)
			var rotation_:=Vector3(PI if actor==0 else 0.0,0 if actor==0 else atan2(direction.x,direction.z),0)
			card.position=Vector3(-.38,1.19,-.73)
			card.rotation=rotation_
			card.scale=Vector3.ONE*_hand_scale(actor)
			card.set_meta("cargo",game.hands[actor][index])
			card.set_meta("rest",destination)
			card.set_meta("rest_rotation",rotation_)
			_travel(card,destination,rotation_,.45,.07*(actor*3+index),.18)
			card_nodes[actor].append(card)
		for index in game.chips[actor]:
			var chip: Node3D=_prop(CONTEST_TOKEN)
			hands_root.add_child(chip)
			chip.position=_chip_position(actor,index,game.chips[actor])
			chip.rotation.y=0.0 if actor==0 else atan2(direction.x,direction.z)
			chip_nodes[actor].append(chip)
	# Restore already surrendered chips when opening a game in progress.
	var spent_count := 0
	for actor in game.chips.size():
		spent_count+=(2 if game.eligible[actor] else 0)-game.chips[actor]
	for index in range(spent_chips_root.get_child_count(),spent_count):
		var chip: Node3D=_prop(CONTEST_TOKEN)
		spent_chips_root.add_child(chip)
		chip.position=_spent_chip_position(index)
		chip.rotation.y=index*.37-.14


func _chip_position(actor: int, index: int, count := 2) -> Vector3:
	var outward:=Vector3.BACK if actor==0 else seat_position(actor).normalized()
	var across:=Vector3(outward.z,0,-outward.x)
	# Center the row beyond the inward card edge, with space for the chip radius.
	var center:=hand_position(actor,1)-outward*(CARD_BOUNDS.size.z*.5*_hand_scale(actor)+.125)
	center.y=CHIP_TABLE_Y
	return center+across*((index-(count-1)*.5)*.21)


func _spent_chip_position(index: int) -> Vector3:
	var stack_index:=int(index/CHIPS_PER_STACK)
	var level:=index%CHIPS_PER_STACK
	return SPENT_CHIP_STACKS[stack_index]+Vector3(sin(index*2.1)*.006,level*CHIP_STACK_STEP,cos(index*1.7)*.006)


func _solid(parent: Node3D, name_: String, position_: Vector3, size_: Vector3, color: Color) -> MeshInstance3D:
	var object:=MeshInstance3D.new()
	object.name=name_
	var mesh:=BoxMesh.new()
	mesh.size=size_
	object.mesh=mesh
	var material:=StandardMaterial3D.new()
	material.albedo_color=color
	material.roughness=.90
	material.specular_mode=BaseMaterial3D.SPECULAR_DISABLED
	object.material_override=material
	parent.add_child(object)
	object.position=position_
	return object


func _prop(scene: PackedScene) -> Node3D:
	var prop: Node3D=scene.instantiate()
	if scene==BALLOT_BOX:
		return prop
	var outline:=ShaderMaterial.new()
	outline.shader=PROP_OUTLINE
	for mesh in prop.find_children("*","MeshInstance3D",true,false):
		for surface in mesh.mesh.get_surface_count():
			var material: StandardMaterial3D=mesh.get_active_material(surface).duplicate()
			material.metallic=0.0
			material.roughness=.90
			material.vertex_color_use_as_albedo=true
			material.specular_mode=BaseMaterial3D.SPECULAR_DISABLED
			material.diffuse_mode=BaseMaterial3D.DIFFUSE_TOON
			if scene==CONTEST_TOKEN:
				material.roughness=.56
				material.metallic_specular=.32
				material.specular_mode=BaseMaterial3D.SPECULAR_SCHLICK_GGX
				material.diffuse_mode=BaseMaterial3D.DIFFUSE_BURLEY
			material.next_pass=outline
			mesh.set_surface_override_material(surface,material)
	return prop


func _bidding_table(game) -> void:
	_clear_choices()
	selected_cargo=-1
	for slot in 4:
		var marker: Node3D=CARGO_SELECTORS.instantiate()
		choices.add_child(marker)
		for index in CARGO_MARKERS.size():
			marker.get_node(CARGO_MARKERS[index]).visible=index==slot
		marker.position=cargo_position(slot)
		cargo_cards.append(marker)
		# Dedicated receiver layer keeps the border on this marker's surfaces.
		for mesh: MeshInstance3D in marker.find_children("*","MeshInstance3D",true,false):
			mesh.layers|=2
		var edge:=_selection_decal(marker,CARGO_SELECTION_BORDER,CARGO_SELECTION_EMISSION,Vector3(.324,.065,.324))
		edge.position.y=.029
		edge.cull_mask=2
		cargo_edges.append(edge)
		var glow:=_selection_decal(choices,CARGO_SELECTION_GLOW,CARGO_SELECTION_GLOW,Vector3(.40,.014,.40))
		glow.position=Vector3(marker.position.x,CHIP_TABLE_Y,marker.position.z)
		glow.albedo_mix=0.0
		glow.emission_energy=.32
		cargo_glows.append(glow)
		_register("Cargo%d"%slot,marker,AABB(Vector3(-.15,0,-.15),Vector3(.30,.052,.30)))
	selection_corners=_selection_decal(choices,CARGO_SELECTION_CORNERS,CARGO_SELECTION_CORNERS,Vector3(.35,.014,.35))
	selection_corners.emission_energy=.75
	selection_corners.albedo_mix=0.0
	var rail: Node3D=COUNT_RAIL.instantiate()
	choices.add_child(rail)
	rail.position=COUNT_POSITION
	_register("Count",rail,AABB(Vector3(-.91,0,-.13),Vector3(1.82,.080,.26)))
	var steps: int=game.MAX_CLAIM_COUNT
	var marks: Node3D=COUNT_MARKS.instantiate()
	for count in range(1,steps+1):
		var mark: Node3D=marks.find_child("Number%d"%count,true,false).duplicate()
		rail.add_child(mark)
		mark.position=Vector3(_count_x(count),.02805,.075)
		count_marks.append(mark)
	var cell_scene: Node3D=COUNT_CELL.instantiate()
	var cell_template: MeshInstance3D=cell_scene.find_child("Cell",true,false)
	count_empty_material=cell_template.get_active_material(0).duplicate()
	count_empty_material.resource_name="CountCellDark"
	count_empty_material.albedo_color=Color("87523c")
	count_empty_material.roughness=.67
	var step:=COUNT_HALF_WIDTH*2.0/steps
	for count in range(1,steps+1):
		var cell: MeshInstance3D=cell_template.duplicate()
		rail.add_child(cell)
		cell.position=Vector3(_count_x(count),COUNT_TRACK_Y,COUNT_TRACK_Z)
		cell.scale.x=step-.006
		count_cells.append(cell)
		var detent: Node3D=marks.find_child("Detent",true,false).duplicate()
		rail.add_child(detent)
		detent.position=Vector3(cell.position.x,.0229,-.057)
	cell_scene.free()
	marks.free()
	tally=COUNT_SLIDER.instantiate()
	choices.add_child(tally)
	tally.position=COUNT_POSITION+Vector3(_count_x(1),COUNT_TRACK_Y,COUNT_TRACK_Z)
	count_handle=tally.find_child("Forged iron horseshoe",true,false)
	count_handle_rest=count_handle.transform
	ballot_box=_prop(BALLOT_BOX)
	choices.add_child(ballot_box)
	ballot_box.position=BOX_POSITION
	box_flap=ballot_box.find_child("SlotFlap",true,false)
	box_latch=ballot_box.find_child("Latch",true,false)
	_register("Challenge",box_latch,AABB(Vector3(-.065,-.065,-.025),Vector3(.13,.13,.07)))
	submit_control=SUBMIT_CONTROL.instantiate()
	choices.add_child(submit_control)
	submit_control.position=SUBMIT_POSITION
	submit_top=submit_control.find_child("PressTop",true,false)
	submit_top_rest=submit_top.position
	submit_wax=submit_control.find_child("WaxStampStem",true,false)
	submit_wax_bounds=submit_wax.get_aabb()
	var pooled_wax: MeshInstance3D=submit_control.find_child("PooledWax",true,false)
	pooled_wax.layers|=4
	submit_edge=_selection_decal(submit_control,SUBMIT_SELECTION_BORDER,SUBMIT_SELECTION_EMISSION,Vector3(.302,.034,.302))
	submit_edge.position.y=.064
	submit_edge.cull_mask=4
	_register("Claim",submit_control,AABB(Vector3(-.197,0,-.18),Vector3(.377,.325,.36)))
	submit_enabled=true
	set_submit_enabled(false)
	var display_surface: Node3D=ballot_box.find_child("ClaimSurface",true,false)
	display_emblem=ballot_box.find_child("DefaultEmblem",true,false)
	claim_card=_make_card(4)
	display_surface.add_child(claim_card)
	claim_card.name="CargoDisplayCard"
	claim_card.position=Vector3(-.13,0,.004)
	claim_card.scale=Vector3.ONE*.42
	claim_card.rotation.x=PI*.5
	claim_card.hide()
	claim_label=_raised_label(display_surface,Vector3(.05,0,.001),85,Color("4d3524"))
	claim_label.name="CargoQuantity"
	claim_label.pixel_size=.00165
	claim_label.max_width=.226
	for index in card_nodes[0].size():
		_register("Hand%d"%index,card_nodes[0][index])
	select_cargo(-1)
	set_count(maxi(1,game.claim_count+1))


func _count_x(count: int) -> float:
	return lerpf(-COUNT_HALF_WIDTH,COUNT_HALF_WIDTH,(float(count)-.5)/current_game.MAX_CLAIM_COUNT)


func count_grab_offset(screen: Vector2) -> float:
	if not is_instance_valid(tally):
		return 0.0
	var pixel:=screen*Vector2(size)/BOARD_SIZE
	var origin:=camera.project_ray_origin(pixel)
	var direction:=camera.project_ray_normal(pixel)
	for mesh: MeshInstance3D in tally.find_children("*","MeshInstance3D",true,false):
		var inverse:=mesh.global_transform.affine_inverse()
		if mesh.get_aabb().intersects_ray(inverse*origin,inverse.basis*direction) is Vector3:
			var point:=table_point(screen,COUNT_POSITION.y+COUNT_INPUT_Y)
			return point.x-tally.position.x
	return 0.0


func count_at(screen: Vector2, grab_offset := 0.0) -> int:
	var point:=table_point(screen,COUNT_POSITION.y+COUNT_INPUT_Y)
	var maximum: int=current_game.max_claim_count()
	var count:=floori(inverse_lerp(-COUNT_HALF_WIDTH,COUNT_HALF_WIDTH,point.x-COUNT_POSITION.x-grab_offset)*current_game.MAX_CLAIM_COUNT)+1
	return clampi(count,mini(current_game.claim_count+1,maximum),maximum)


func set_count(value: int) -> void:
	var maximum: int=current_game.max_claim_count()
	value=clampi(value,mini(current_game.claim_count+1,maximum),maximum)
	end_count_drag(true)
	selected_count=value
	if is_instance_valid(tally):
		var destination:=COUNT_POSITION.x+_count_x(value)
		count_tween=create_tween().bind_node(tally).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		count_tween.tween_property(tally,"position:x",destination,COUNT_SETTLE_TIME)
		_refresh_count_marks()


func _refresh_count_marks() -> void:
	var maximum: int=current_game.max_claim_count()
	for index in count_cells.size():
		count_cells[index].set_surface_override_material(0,null if index<selected_count else count_empty_material)
	for index in count_marks.size():
		var count:=index+1
		var tint:=Color("8c8270") if count<=current_game.claim_count or count>maximum else Color.WHITE
		for mesh: MeshInstance3D in count_marks[index].find_children("*","MeshInstance3D",true,false):
			for surface in mesh.mesh.get_surface_count():
				var original: StandardMaterial3D=mesh.mesh.surface_get_material(surface)
				var material: StandardMaterial3D=mesh.get_surface_override_material(surface)
				if material==null:
					material=original.duplicate()
					mesh.set_surface_override_material(surface,material)
				material.albedo_color=original.albedo_color*tint


func begin_count_drag(screen: Vector2) -> float:
	# Capture the visible handle before interrupting its previous landing.
	var grab_offset:=count_grab_offset(screen)
	if count_tween!=null:
		count_tween.kill()
		count_tween=null
	count_dragging=true
	count_drag_speed=0.0
	count_end_side=0
	count_sound_after_usec=0
	count_last_pointer_x=table_point(screen,COUNT_POSITION.y+COUNT_INPUT_Y).x-grab_offset
	count_last_input_usec=Time.get_ticks_usec()
	drag_count_to(screen,grab_offset)
	return grab_offset


func drag_count_to(screen: Vector2, grab_offset := 0.0) -> void:
	if not count_dragging or not is_instance_valid(tally):
		return
	var maximum: int=current_game.max_claim_count()
	var minimum: int=mini(current_game.claim_count+1,maximum)
	var step: float=COUNT_HALF_WIDTH*2.0/current_game.MAX_CLAIM_COUNT
	var raw_x:=table_point(screen,COUNT_POSITION.y+COUNT_INPUT_Y).x-grab_offset
	var now:=Time.get_ticks_usec()
	var elapsed:=maxf(float(now-count_last_input_usec)/1000000.0,.001)
	count_drag_speed=clampf((raw_x-count_last_pointer_x)/elapsed,-4.0,4.0)
	count_last_pointer_x=raw_x
	count_last_input_usec=now
	var left:=COUNT_POSITION.x+_count_x(minimum)
	var right:=COUNT_POSITION.x+_count_x(maximum)
	var position_x:=clampf(raw_x,left,right)
	var fractional_count: float=(position_x-COUNT_POSITION.x-_count_x(1))/step+1.0
	tally.position.x=position_x
	var changed:=false
	if absf(fractional_count-selected_count)>.5+COUNT_HYSTERESIS:
		var value:=clampi(roundi(fractional_count),minimum,maximum)
		changed=value!=selected_count
		selected_count=value
		if changed:
			count_angle=clampf(count_angle+signf(count_drag_speed)*deg_to_rad(.35),-deg_to_rad(2.5),deg_to_rad(2.5))
			_refresh_count_marks()
	if (count_end_side<0 and raw_x>left+step*.12) or (count_end_side>0 and raw_x<right-step*.12):
		count_end_side=0
	var end_side:=-1 if raw_x<left-step*.02 else (1 if raw_x>right+step*.02 else 0)
	if end_side!=0 and end_side!=count_end_side:
		count_end_side=end_side
		prop_sound.emit("count_stop",tally.position)
		count_sound_after_usec=now+65000
	elif changed and now>=count_sound_after_usec:
		prop_sound.emit("count_tick",tally.position)
		count_sound_after_usec=now+45000


func end_count_drag(canceled := false) -> void:
	if not count_dragging and not canceled:
		return
	var was_dragging:=count_dragging
	count_dragging=false
	count_drag_speed=0.0
	count_end_side=0
	if count_tween!=null:
		count_tween.kill()
		count_tween=null
	if not is_instance_valid(tally):
		count_angle=0.0
		return
	var destination:=COUNT_POSITION.x+_count_x(selected_count)
	if canceled:
		tally.position.x=destination
		count_angle=0.0
		if is_instance_valid(count_handle):
			count_handle.transform=count_handle_rest
		return
	count_tween=create_tween().bind_node(tally).set_parallel(true)
	count_tween.tween_property(tally,"position:x",destination,COUNT_SETTLE_TIME).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	count_tween.tween_property(self,"count_angle",0.0,COUNT_SETTLE_TIME).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	if was_dragging:
		count_tween.chain().tween_callback(func(): prop_sound.emit("count_settle",tally.position))


func _update_count_handle(delta: float) -> void:
	if not is_instance_valid(count_handle):
		return
	if count_dragging:
		count_drag_speed*=exp(-18.0*delta)
		var target_angle:=clampf(deg_to_rad(.8)+count_drag_speed*.018,-deg_to_rad(2.5),deg_to_rad(2.5))
		count_angle=lerpf(count_angle,target_angle,1.0-exp(-32.0*delta))
	var turn:=Basis(Vector3.UP,count_angle if motion_enabled else 0.0)
	count_handle.transform=Transform3D(turn,COUNT_HANDLE_PIVOT-turn*COUNT_HANDLE_PIVOT)*count_handle_rest


func select_cargo(value: int) -> void:
	hover("")
	if seen_phase!=0 or selected_cargo==value:
		return
	selected_cargo=value
	selection_flash=.30 if value>=0 else 0.0
	if value>=0 and is_instance_valid(selection_corners):
		selection_corners.position=Vector3(cargo_position(value).x,CHIP_TABLE_Y,cargo_position(value).z)
	for slot in cargo_cards.size():
		var entry: Dictionary=targets.get("Cargo%d"%slot,{})
		if entry.get("tween")!=null:
			entry.tween.kill()
		entry.tween=null
		cargo_cards[slot].position=cargo_position(slot)
		cargo_cards[slot].rotation=entry.rotation
	_update_cargo_feedback(0.0)


func _selection_decal(parent: Node3D, color: Texture2D, emission: Texture2D, dimensions: Vector3) -> Decal:
	var decal:=Decal.new()
	parent.add_child(decal)
	decal.size=dimensions
	decal.texture_albedo=color
	decal.texture_emission=emission
	decal.emission_energy=.30
	decal.upper_fade=0.0
	decal.lower_fade=0.0
	decal.normal_fade=.5
	decal.modulate.a=0.0
	decal.visible=false
	return decal


func _update_cargo_feedback(delta: float) -> void:
	if not is_instance_valid(selection_corners):
		return
	selection_flash=maxf(0.0,selection_flash-delta)
	for slot in cargo_edges.size():
		var selected:=slot==selected_cargo
		var hovered:=hover_id=="Cargo%d"%slot
		var opacity:=1.0 if selected else (.22 if hovered else 0.0)
		cargo_edges[slot].modulate.a=move_toward(cargo_edges[slot].modulate.a,opacity,delta*9.0)
		cargo_edges[slot].visible=cargo_edges[slot].modulate.a>.001
		cargo_glows[slot].modulate.a=move_toward(cargo_glows[slot].modulate.a,.72 if selected else 0.0,delta*6.0)
		cargo_glows[slot].visible=cargo_glows[slot].modulate.a>.001
	var flash:=selection_flash/.30
	selection_corners.visible=flash>0.0
	selection_corners.modulate.a=sin(flash*PI)*.90
	selection_corners.scale=Vector3.ONE*(1.04+.18*flash*flash)
	if is_instance_valid(submit_edge):
		var opacity:=.85 if submit_enabled else 0.0
		if submit_pulse>0.0:
			opacity=1.0
		submit_edge.modulate.a=move_toward(submit_edge.modulate.a,opacity,delta*8.0)
		submit_edge.visible=submit_edge.modulate.a>.001


func set_submit_enabled(enabled: bool) -> void:
	if submit_enabled==enabled or not is_instance_valid(submit_top):
		return
	submit_enabled=enabled
	if not enabled:
		submit_pressed=false


func set_submit_pressed(pressed: bool) -> void:
	submit_pressed=pressed and submit_enabled


func cancel_submit_press(canceled := true) -> void:
	submit_pressed=false
	if canceled:
		submit_pulse=0.0
		if is_instance_valid(submit_top):
			submit_press_amount=0.0
			_apply_submit_pose(0.0)


func pulse_submit() -> void:
	if not is_instance_valid(submit_top):
		return
	submit_pulse=.30
	prop_sound.emit("detent",submit_control.position)


func _update_submit_control(delta: float) -> void:
	if not is_instance_valid(submit_top):
		return
	submit_pulse=maxf(0,submit_pulse-delta)
	var pressing:=submit_pressed or submit_pulse>.16
	var duration:=.10 if pressing else .18
	submit_press_amount=move_toward(submit_press_amount,1.0 if pressing else 0.0,delta/duration)
	_apply_submit_pose(smoothstep(0.0,1.0,submit_press_amount))


func _apply_submit_pose(amount: float) -> void:
	var travel:=SUBMIT_TRAVEL*amount
	submit_top.position=submit_top_rest-Vector3(0,travel,0)
	# Keep the wax foot seated while the cap compresses the existing stem.
	var height_scale:=1.0-travel/submit_wax_bounds.size.y
	submit_wax.scale=Vector3(1.0,height_scale,1.0)
	submit_wax.position.y=travel+submit_wax_bounds.position.y*(1.0-height_scale)


func begin_drag(id: String) -> void:
	if id!="Challenge" and not id.begins_with("Boat"):
		return
	hover("")
	drag_id=id
	if id=="Challenge":
		latch_drag_origin=target_point(id)
	if targets.has(id) and targets[id].tween!=null:
		targets[id].tween.kill()


func drag_to(screen: Vector2) -> void:
	if not targets.has(drag_id):
		return
	if drag_id=="Challenge":
		latch_pull=clampf((screen.y-latch_drag_origin.y)/55.0,0.0,1.0)
		box_latch.rotation.x=-latch_pull*.95
		return
	var node: Node3D=targets[drag_id].node
	var point:=table_point(screen,1.38)
	node.position=Vector3(clampf(point.x,-1.4,1.4),1.38,clampf(point.z,-1.1,1.1))
	node.rotation=Vector3(-.18,0,.05)


func end_drag() -> void:
	drag_id=""
	latch_pull=0.0
	if is_instance_valid(box_latch) and not reveal_started:
		box_latch.rotation.x=0


func prepare_claim(cargo: int) -> void:
	pending_claim_position=cargo_cards[cargo].position+Vector3(0,.08,0)
	pending_claim_rotation=cargo_cards[cargo].rotation
	pending_claim_scale=Vector3.ONE*1.65


func _hand_fan_position(index: int) -> Vector3:
	var spread: float=index-(card_nodes[0].size()-1)*.5
	return HAND_FAN_ORIGIN+Basis(Vector3.RIGHT,HAND_TILT)*Vector3(spread*.32,index*.020,absf(spread)*.045)


func _stop_hand_tweens() -> void:
	if card_nodes.is_empty():
		return
	for card: Node3D in card_nodes[0]:
		for key in ["peek_tween","hand_hover_tween"]:
			if card.has_meta(key):
				card.get_meta(key).kill()


func toggle_hand() -> void:
	if current_game==null:
		return
	if current_game.can_act(0):
		hand_turn=Vector2i(current_game.deal_number,current_game.claim_count)
	peek(not peek_open)


func _move_hand_card(card: Node3D, destination: Vector3, rotation_: Vector3, scale_: Vector3, seconds: float, delay_ := 0.0) -> void:
	var start:=card.position
	var start_rotation:=card.rotation
	var start_scale:=card.scale
	var spread: float=card_nodes[0].find(card)-(card_nodes[0].size()-1)*.5
	# Separate the paper edges before turning the cards through one another.
	var separated_start:=Vector3(spread*.56,start.y+.10,start.z)
	var separated_end:=Vector3(spread*.56,destination.y+.10,destination.z)
	var tween:=create_tween().bind_node(card)
	tween.tween_interval(delay_)
	tween.tween_property(card,"position",separated_start,seconds*.2).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	tween.tween_method(func(t: float):
		card.position=separated_start.lerp(separated_end,t)+Vector3(0,sin(t*PI)*.15,0)
		card.rotation=start_rotation.lerp(rotation_,t)
		card.scale=start_scale.lerp(scale_,t),0.0,1.0,seconds*.6).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	tween.tween_property(card,"position",destination,seconds*.2).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN)
	card.set_meta("peek_tween",tween)


func peek(open_: bool) -> void:
	if open_==peek_open or current_game==null or card_nodes.is_empty() or card_nodes[0].is_empty():
		return
	if open_ and (current_game.phase!=current_game.Phase.BIDDING or current_game.revealing or current_game.chips[0]<=0):
		return
	peek_open=open_
	_stop_hand_tweens()
	if hover_id.begins_with("Hand"):
		hover_id=""
	for index in card_nodes[0].size():
		var card: Node3D=card_nodes[0][index]
		var destination: Vector3=card.get_meta("rest")
		var rotation_: Vector3=card.get_meta("rest_rotation")
		var scale_:=Vector3.ONE*1.15
		if open_:
			var spread: float=index-(card_nodes[0].size()-1)*.5
			destination=_hand_fan_position(index)
			rotation_=(Basis(Vector3.RIGHT,HAND_TILT)*Basis(Vector3.UP,-spread*.16)).get_euler()
			scale_=Vector3.ONE*HAND_SCALE
		_move_hand_card(card,destination,rotation_,scale_,.56)
	prop_sound.emit("paper",hand_position(0,1))


func update_table(game, animate := false, chinese := true) -> void:
	current_game=game
	english=not chinese
	if seen_deal!=game.deal_number:
		seen_deal=game.deal_number
		reveal_started=false
		loss_shown=false
		seen_claimant=-1
		seen_count=0
		_deal_hands(game)
		_bidding_table(game)
		if intro_finished and motion_enabled:
			show_overview()
	if seen_phase!=game.phase:
		seen_phase=game.phase
		match game.phase:
			game.Phase.STOCK:
				_stock_table(game)
			game.Phase.MANIFEST:
				_manifest_table(game)
			game.Phase.AWARDED:
				_winner(game)
	if game.phase==game.Phase.BIDDING:
		if game.claim_count!=seen_count or game.claimant!=seen_claimant:
			seen_count=game.claim_count
			seen_claimant=game.claimant
			_show_claim(game,animate)
		if game.revealing and not reveal_started:
			_reveal(game)
		if game.last_action=="settled" and not loss_shown:
			_lose_chip(game)
	elif game.phase==game.Phase.MANIFEST:
		_update_manifest(game)
	_localize(game)


func _show_claim(game, animate: bool) -> void:
	if not inspection_active:
		peek(false)
	select_cargo(-1)
	set_count(mini(game.max_claim_count(),game.claim_count+1))
	if not animate:
		_display_claim(game)
		return
	claim_in_flight=true
	var card:=_make_card(game.claim_cargo)
	choices.add_child(card)
	card.scale=pending_claim_scale if game.claimant==0 and pending_claim_position!=Vector3.ZERO else Vector3.ONE*1.65
	card.position=pending_claim_position if game.claimant==0 and pending_claim_position!=Vector3.ZERO else hand_position(game.claimant,0,1)
	card.rotation=pending_claim_rotation if game.claimant==0 else Vector3(-.18,0,.12)
	pending_claim_position=Vector3.ZERO
	var tween:=create_tween().bind_node(card)
	tween.set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN_OUT)
	tween.tween_property(card,"position",CLAIM_POSITION+Vector3(0,.23,0),.30)
	tween.parallel().tween_property(card,"rotation",SLOT_ROTATION,.30)
	tween.parallel().tween_property(card,"scale",Vector3.ONE*1.22,.30)
	tween.tween_callback(func(): prop_sound.emit("paper",CLAIM_POSITION))
	tween.tween_property(box_flap,"rotation:x",-.95,.10)
	tween.tween_property(card,"position",BOX_POSITION+Vector3(0,.245,.025),.32).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tween.tween_callback(card.hide)
	tween.tween_property(box_flap,"rotation:x",0.0,.10)
	tween.tween_callback(func():
		claim_in_flight=false
		_display_claim(game)
		prop_sound.emit("latch",CLAIM_POSITION)
		card.queue_free())
	if motion_enabled and player_focused:
		show_overview()
	action_time=maxf(action_time,.95)


func _display_claim(game) -> void:
	if not is_instance_valid(claim_card):
		return
	claim_card.visible=game.claimant>=0
	display_emblem.visible=true
	if game.claimant<0:
		claim_label.text=""
		return
	_set_value(claim_card,game.claim_cargo)
	var count: int=game.actual_count if reveal_count_shown else game.claim_count
	claim_label.text="× %d"%count


func _reveal(game) -> void:
	reveal_started=true
	peek_open=false
	_stop_hand_tweens()
	hover_id=""
	for child in choices.get_children():
		if child!=ballot_box:
			child.hide()
	var latch_tween:=create_tween().bind_node(box_latch)
	latch_tween.tween_property(box_latch,"rotation:x",-.95,.20).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	latch_tween.parallel().tween_property(box_flap,"rotation:x",-.95,.28)
	latch_tween.tween_callback(func(): prop_sound.emit("latch",box_latch.global_position))
	var matching: Array[Node3D]=[]
	for actor in card_nodes.size():
		for index in card_nodes[actor].size():
			var card: Node3D=card_nodes[actor][index]
			if actor==0:
				_move_hand_card(card,card.get_meta("rest"),Vector3.ZERO,Vector3.ONE*1.15,.56,.42)
			else:
				_flip(card,game.hands[actor][index],.42+actor*.30+index*.07)
			if game.hands[actor][index]==game.claim_cargo:
				matching.append(card)
	for index in matching.size():
		var row_size:=mini(5,matching.size()-int(index/5)*5)
		var destination:=Vector3((index%5-(row_size-1)*.5)*.33,1.111,.07+int(index/5)*.44)
		_travel(matching[index],destination,Vector3.ZERO,.50,1.95+index*.07,.18)
	action_time=maxf(action_time,2.4)
	var reveal_tween:=create_tween().bind_node(ballot_box)
	var revealed_deal: int=game.deal_number
	reveal_tween.tween_interval(action_time)
	reveal_tween.tween_callback(func():
		if game==current_game and game.deal_number==revealed_deal and game.revealing:
			reveal_count_shown=true
			_display_claim(game)
			_update_notice(game))
	if motion_enabled and player_focused:
		show_overview()


func _lose_chip(game) -> void:
	loss_shown=true
	if chip_nodes[game.loser].size()<=game.chips[game.loser]:
		return
	var chip: Node3D=chip_nodes[game.loser].pop_back()
	for remaining in chip_nodes[game.loser].size():
		var survivor: Node3D=chip_nodes[game.loser][remaining]
		var settle:=create_tween().bind_node(survivor)
		settle.tween_property(survivor,"position",_chip_position(game.loser,remaining,chip_nodes[game.loser].size()),.18).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	var index:=spent_chips_root.get_child_count()
	chip.reparent(spent_chips_root)
	var start:=chip.position
	var destination:=_spent_chip_position(index)
	var tween:=create_tween().bind_node(chip)
	var travel_height:=CHIP_TABLE_Y+CHIPS_PER_STACK*CHIP_STACK_STEP+.05
	tween.tween_property(chip,"position:y",travel_height,.12)
	var route: Array[Vector3]=[]
	# Back-row chips first pass the box on their own side, then cross its front.
	if start.z<-.24:
		route.append(Vector3(start.x,travel_height,-.24))
	route.append(Vector3(SPENT_CHIP_STACKS[0].x,travel_height,-.24))
	route.append(Vector3(destination.x,travel_height,destination.z))
	route.append(destination)
	for point in route:
		tween.tween_property(chip,"position",point,.22).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
		tween.parallel().tween_property(chip,"rotation:y",index*.37-.14,.22)
	tween.tween_callback(func(): prop_sound.emit("token",destination))
	action_time=maxf(action_time,.18+route.size()*.22)


func _winner(game) -> void:
	if winner_shown:
		return
	winner_shown=true
	_clear_choices()
	if game.loser>=0:
		_lose_chip(game)
	seal=_prop(OFFICE_SEAL)
	choices.add_child(seal)
	seal.scale=Vector3.ONE*1.25
	seal.position=Vector3(0,1.40,0)
	var destination:=hand_position(game.leader,0,1)+Vector3(0,.008,-.25)
	_travel(seal,destination,Vector3.ZERO,.9,0,.35)
	_register("Seal",seal,AABB(Vector3(-.10,0,-.09),Vector3(.20,.28,.18)))
	targets.Seal.rest=destination
	if motion_enabled and player_focused:
		show_overview()


func _clear_hands() -> void:
	peek_open=false
	_stop_hand_tweens()
	hands_root.hide()
	spent_chips_root.hide()


func _make_seal(position_: Vector3) -> void:
	seal=_prop(OFFICE_SEAL)
	choices.add_child(seal)
	seal.scale=Vector3.ONE*1.25
	seal.position=Vector3(position_.x,1.108,position_.z)
	_register("Seal",seal,AABB(Vector3(-.10,0,-.09),Vector3(.20,.28,.18)))


func _stock_table(game) -> void:
	_clear_choices()
	_clear_hands()
	for slot in 4:
		var card:=_make_card(slot)
		choices.add_child(card)
		card.position=Vector3((slot-1.5)*.59,1.116,.05)
		card.scale=Vector3.ONE*2
		_label(card,"1",Vector3(0,.012,-.12),25,Color("4c5945"))
		_register("Stock%d"%slot,card)
		_label(choices,"%d G"%game.stock_cost(game.CARGOS[slot]),card.position+Vector3(0,.005,.48),43,Color("374437"))
	_make_seal(Vector3(0,1.19,1.12))


func _manifest_table(game) -> void:
	_clear_choices()
	_clear_hands()
	for slot in 4:
		var card:=_make_card(slot)
		choices.add_child(card)
		card.position=Vector3((slot-1.5)*.53,1.114,-.30)
		card.scale=Vector3.ONE*1.6
		cargo_cards.append(card)
		_register("Cargo%d"%slot,card)
	for slot in 3:
		var lane:=_paper()
		choices.add_child(lane)
		lane.position=Vector3((slot-1)*.52,1.145,.54)
		lane.scale=Vector3(1.5,1,2.55)
		_register("Lane%d"%slot,lane)
		for progress in 6:
			_label(choices,str(progress),boat_position(slot,progress)+Vector3(-.14,-.045,0),31,Color("344b41"))
		var boat: Node3D=BOAT.instantiate()
		choices.add_child(boat)
		boat.scale=Vector3.ONE*.095
		boat.position=boat_position(slot,game.starts[slot])
		boats.append(boat)
		_register("Boat%d"%slot,boat,AABB(Vector3(-1,-.5,-2.5),Vector3(2,2.8,5)))
	_make_seal(Vector3(0,1.19,1.27))


func _update_manifest(game) -> void:
	for slot in cargo_cards.size():
		var excluded: bool=game.CARGOS[slot] not in game.goods
		cargo_cards[slot].position=Vector3((slot-1.5)*.53,1.114+(.026 if excluded else 0),-.30-(.16 if excluded else 0))
		cargo_cards[slot].rotation=Vector3(0,0,.14 if excluded else 0)
		_set_card_tint(cargo_cards[slot],Color(.58,.58,.58) if excluded else Color.WHITE)
		targets["Cargo%d"%slot].rest=cargo_cards[slot].position
	for slot in boats.size():
		var boat: Node3D=boats[slot]
		if boat.get_meta("cargo","")!=game.goods[slot]:
			if boat.has_node("Cargo"):
				var old:=boat.get_node("Cargo")
				boat.remove_child(old)
				old.queue_free()
			var cargo: Node3D=CARGO_MODELS[game.CARGOS.find(game.goods[slot])].instantiate()
			cargo.name="Cargo"
			boat.add_child(cargo)
			boat.set_meta("cargo",game.goods[slot])
		if drag_id!="Boat%d"%slot:
			if boat.has_meta("move_tween"):
				boat.get_meta("move_tween").kill()
			var movement:=create_tween().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
			movement.tween_property(boat,"position",boat_position(slot,game.starts[slot]),.20)
			boat.set_meta("move_tween",movement)
			targets["Boat%d"%slot].rest=boat_position(slot,game.starts[slot])


func progress_at(screen: Vector2) -> int:
	return clampi(roundi((.91-table_point(screen,1.15).z)/.15),0,5)


func _localize(game) -> void:
	if not claim_in_flight:
		_display_claim(game)
	_update_notice(game)


func pay_stock(slot: int) -> void:
	var card: Node3D=targets["Stock%d"%slot].node
	_travel(card,Vector3(.0,1.4,1.26),Vector3(-.45,0,0),.65,0,.26)
	for index in 3:
		var coin: Node3D=COIN.instantiate()
		choices.add_child(coin)
		coin.position=Vector3(.05+index*.13,1.2,1.2)
		_travel(coin,Vector3(.0,1.18+index*.02,-.88),Vector3.ZERO,.52,index*.09,.15)


func stamp_seal() -> void:
	if not is_instance_valid(seal):
		return
	var height:=seal.position.y
	var tween:=create_tween()
	tween.tween_property(seal,"position:y",height+.22,.16).set_trans(Tween.TRANS_SINE)
	tween.tween_property(seal,"position:y",height,.12).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tween.tween_callback(func(): contact.emit(.75))
	tween.tween_property(seal,"position:y",height+.025,.07)
	tween.tween_property(seal,"position:y",height,.10)
	action_time=maxf(action_time,.48)


func sail_animation() -> void:
	_update_notice(current_game)
	if motion_enabled and player_focused:
		show_overview()
	stamp_seal()
	for slot in boats.size():
		var boat: Node3D=boats[slot]
		_travel(boat,boat.position+Vector3(0,.08,-.7),Vector3.ZERO,.65,.3+slot*.10,.04)


func _restore_materials() -> void:
	var wood_materials := {}
	for mesh in $World.find_children("*","MeshInstance3D",true,false):
		for surface in mesh.mesh.get_surface_count():
			var material: Material = mesh.get_active_material(surface)
			if not material is StandardMaterial3D:
				continue
			var key := material.resource_name
			if key == "sea":
				var sea := ShaderMaterial.new()
				sea.shader = SEA
				mesh.set_surface_override_material(surface,sea)
			elif WOOD_COLORS.has(key):
				var colors: Array = WOOD_COLORS[key]
				var material_key: String = key
				if mesh.name == "Table" and TABLE_WOOD_COLORS.has(key):
					colors = TABLE_WOOD_COLORS[key]
					material_key = "Table/" + key
				if not wood_materials.has(material_key):
					var timber := ShaderMaterial.new()
					timber.shader = WOOD
					timber.set_shader_parameter("dark_color",Color(colors[0]))
					timber.set_shader_parameter("light_color",Color(colors[1]))
					wood_materials[material_key] = timber
				mesh.set_surface_override_material(surface,wood_materials[material_key])
			else:
				var plain: StandardMaterial3D = material.duplicate()
				plain.vertex_color_use_as_albedo = false
				plain.roughness = maxf(plain.roughness,.55)
				mesh.set_surface_override_material(surface,plain)
