extends SceneTree

func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	var main_path: String = ProjectSettings.get_setting("application/run/main_scene")
	assert(main_path == "res://demo/tropical_harbor_3d/fleet_harbor.tscn")
	var packed := load(main_path) as PackedScene
	assert(packed != null)
	var harbor = packed.instantiate()
	root.add_child(harbor)
	current_scene = harbor
	for i in 3:
		await process_frame
	assert(harbor.ships.size() == 3)
	assert(harbor.coast.buildings.size() == 9)
	assert(harbor.environment.sand_material.get_shader_parameter("ground_surface_enabled"))
	assert(harbor.environment.sand_material.get_shader_parameter("cliff_region_enabled"))
	assert(harbor.environment.sand_material.get_shader_parameter("ground_detail_enabled"))
	assert(FileAccess.file_exists("res://demo/tropical_harbor_3d/assets/reference/shore_relief_height.json"))
	harbor.ui.character_button.pressed.emit()
	await process_frame
	var menu = harbor.ui.character_screen
	assert(is_instance_valid(menu) and menu.visible)
	assert(menu.choice_buttons.size() == 6)
	for i in 6:
		menu.choice_buttons[i].pressed.emit()
		await process_frame
		assert(menu.selected_index == i)
		if i != 3:
			assert(menu._video.stream != null)
	menu.confirm_button.pressed.emit()
	await process_frame
	assert(harbor.state.players[harbor.state.current_player].character_id == "Kage")
	harbor.ui._close_character_select()
	paused = false
	harbor.ui.roll_button.pressed.emit()
	await process_frame
	assert(harbor.is_moving())
	print("ANDROID_PACKAGE_SMOKE_OK: main scene, 9 coast assets, 3 ships, ground textures, 6 characters, 5 videos, character confirmation, sailing")
	quit(0)
