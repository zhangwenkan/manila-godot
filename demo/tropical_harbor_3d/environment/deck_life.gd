extends Node
## Independent of game/camera animation: inspecting the game still feels alive.
const FABRIC = preload("res://demo/tropical_harbor_3d/materials/deck_fabric.gdshader")
const ROPE = preload("res://demo/tropical_harbor_3d/materials/deck_rope.gdshader")
const SEA = preload("res://demo/tropical_harbor_3d/materials/election_sea.gdshader")
const SURF = preload("res://demo/tropical_harbor_3d/assets/auction/deck_sea_air.wav")
const CREAK = preload("res://demo/tropical_harbor_3d/assets/coast/winch_creak.wav")
var live_time := 0.0
var wind_strength := 0.75
var active := true
var running := true
var focused := true
var audio_enabled := true
var materials: Array[ShaderMaterial] = []
var bindings: Array[Dictionary] = []
var surf := AudioStreamPlayer.new()
var creak := AudioStreamPlayer3D.new()
var next_creak := 11.0

func setup(stage: SubViewport) -> void:
	for node in stage.find_children("*", "MeshInstance3D", true, false):
		var mesh := node as MeshInstance3D
		for surface in mesh.mesh.get_surface_count():
			var original := mesh.get_active_material(surface)
			if original is ShaderMaterial and original.shader == SEA:
				materials.append(original)
				bindings.append({"kind":"sea", "mesh":mesh, "surface":surface})
			elif original is StandardMaterial3D and original.resource_name in ["Deck weathered canvas", "Mainmast laid hemp rope"]:
				var fabric: bool = original.resource_name == "Deck weathered canvas"
				var material := ShaderMaterial.new()
				material.shader = FABRIC if fabric else ROPE
				material.set_shader_parameter("surface_color", original.albedo_texture)
				material.set_shader_parameter("surface_normal", original.normal_texture)
				material.set_shader_parameter("surface_roughness", original.roughness_texture)
				mesh.set_surface_override_material(surface, material)
				mesh.extra_cull_margin = maxf(mesh.extra_cull_margin, 0.09)
				materials.append(material)
				bindings.append({"kind":"fabric" if fabric else "rope", "mesh":mesh, "surface":surface})
	surf.name = "SeaAndAir"
	add_child(surf)
	var loop := SURF.duplicate() as AudioStreamWAV
	loop.loop_mode = AudioStreamWAV.LOOP_FORWARD
	loop.loop_begin = 0
	loop.loop_end = int(loop.get_length() * loop.mix_rate)
	surf.stream = loop
	surf.volume_db = -24.0
	creak.name = "OccasionalTimberCreak"
	stage.get_node("World").add_child(creak)
	creak.position = Vector3(-2.4, 1.0, -2.1)
	creak.stream = CREAK
	creak.volume_db = -30.0
	creak.unit_size = 4.0
	creak.max_distance = 15.0
	sample_at(0.0)
	_sync_audio()

func _process(delta: float) -> void:
	if not active or not running or not focused:
		return
	sample_at(live_time + minf(delta, 0.1))
	if audio_enabled:
		surf.volume_db = lerpf(surf.volume_db, -24.0 + (wind_strength - 0.75) * 2.0, minf(delta, 0.1))
		if live_time >= next_creak:
			creak.pitch_scale = 0.83 + 0.07 * sin(live_time * 0.41)
			creak.play()
			next_creak = live_time + 18.0 + 9.0 * (0.5 + 0.5 * sin(live_time * 1.37))

func sample_at(time: float) -> void:
	live_time = maxf(time, 0.0)
	wind_strength = 0.70 + 0.19 * sin(live_time * 0.47) + 0.11 * sin(live_time * 1.13 + 0.6)
	for material in materials:
		material.set_shader_parameter("live_time", live_time)
		material.set_shader_parameter("wind_strength", wind_strength)

func set_active(value: bool) -> void:
	active = value
	_sync_audio()

func set_running(value: bool) -> void:
	running = value
	next_creak = live_time + 11.0
	_sync_audio()

func set_audio_enabled(value: bool) -> void:
	audio_enabled = value
	_sync_audio()

func _sync_audio() -> void:
	if not is_instance_valid(surf) or surf.stream == null:
		return
	if active and running and focused and audio_enabled:
		if not surf.playing:
			surf.play(fmod(live_time, surf.stream.get_length()))
	else:
		surf.stop()
		creak.stop()

func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		focused = false
		_sync_audio()
	elif what == NOTIFICATION_APPLICATION_FOCUS_IN:
		focused = true
		_sync_audio()

func _exit_tree() -> void:
	if is_instance_valid(surf): surf.stop()
	if is_instance_valid(creak): creak.stop()
