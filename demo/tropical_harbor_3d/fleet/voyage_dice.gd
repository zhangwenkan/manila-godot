extends CanvasLayer

signal die_settled(cargo: String, value: int)
signal result_delivered(cargo: String, value: int)

const STATE = preload("res://demo/tropical_harbor_3d/fleet/fleet_state.gd")
const DIE = preload("res://demo/tropical_harbor_3d/assets/voyage_dice/cargo_die.glb")
const TRAY = preload("res://demo/tropical_harbor_3d/assets/voyage_dice/sailcloth_tray.glb")
const LINEN = preload("res://demo/tropical_harbor_3d/materials/voyage_dice.gdshader")
const CLOTH = preload("res://demo/tropical_harbor_3d/fleet/tray_cloth.gd")
const REWARD = preload("res://demo/tropical_harbor_3d/ui/voyage_reward.gd")
const KNOCK = preload("res://demo/tropical_harbor_3d/assets/voyage_dice/die_knock.wav")
const FACE_NORMALS := [Vector3.UP, Vector3.BACK, Vector3.RIGHT, Vector3.LEFT, Vector3.FORWARD, Vector3.DOWN]
const DIE_SIZE := 1.25
const CASTS = preload("res://demo/tropical_harbor_3d/assets/voyage_dice/casts.res")
const CLACK = preload("res://demo/tropical_harbor_3d/assets/voyage_dice/die_clack.wav")
const CUBE_AXES := [Vector3.UP, Vector3.DOWN, Vector3.RIGHT, Vector3.LEFT, Vector3.BACK, Vector3.FORWARD]
const EYE := Vector3(.53, 8.4, 6.5)
const CAST_DELAY := .16
const PLAYBACK_SPEED := .91
const READ_TIME := .83
const RETRACT := .32
const PANEL_ASPECT := 1.55

var active := false
var elapsed := 0.0
var launch_time := 0.0
var viewport := SubViewport.new()
var shot := Camera3D.new()
var panel := Control.new()
var anchor: Control
var thrown: Array[Dictionary] = []
var variation := RandomNumberGenerator.new()
var bodies: Array[Node3D] = []
var rewards: Array[Control] = []
var taps: Array[AudioStreamPlayer] = []
var finishes: Dictionary = {}
var casts_by_count := [[], [], []]
var last_cast := ["", "", ""]
var clip: Animation
var contacts := PackedVector4Array()
var next_contact := 0
var next_voice := 0
var cloth := CLOTH.new()
var canvas := ShaderMaterial.new()
var cloth_impacts: Array[Vector4] = []
var next_impact := 0


func _ready() -> void:
    layer = 5
    hide()
    variation.randomize()
    for clip_name in CASTS.get_animation_list():
        var count := int(String(clip_name).get_slice("_", 0))
        casts_by_count[count - 1].append(clip_name)
    var harbor := get_parent() as Node3D
    viewport.world_3d = World3D.new()
    viewport.transparent_bg = true
    viewport.gui_disable_input = true
    viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED
    viewport.msaa_3d = Viewport.MSAA_2X
    viewport.positional_shadow_atlas_size = 0
    add_child(viewport)
    # Only the small transparent foreground is rendered here. The live harbor
    # and its camera keep ownership of the main viewport throughout the roll.
    var env := harbor.get_world_3d().environment.duplicate(true) as Environment
    env.background_mode = Environment.BG_CLEAR_COLOR
    viewport.world_3d.environment = env
    var sun := harbor.get_node("WarmAfternoon").duplicate() as DirectionalLight3D
    sun.directional_shadow_max_distance = 19.0
    sun.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
    sun.shadow_normal_bias = .26
    viewport.add_child(sun)
    viewport.add_child(shot)
    shot.projection = Camera3D.PROJECTION_ORTHOGONAL
    shot.size = 8.48 / PANEL_ASPECT
    shot.near = .15
    shot.far = 24
    shot.position = EYE
    shot.look_at(Vector3(0, .94, -.14))
    shot.rotate_object_local(Vector3.BACK, -.023)
    var tray := TRAY.instantiate() as Node3D
    viewport.add_child(tray)
    canvas.shader = LINEN
    cloth.apply(canvas)
    _apply_material(tray, "Sailcloth", canvas)
    panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(panel)
    var render := TextureRect.new()
    render.mouse_filter = Control.MOUSE_FILTER_IGNORE
    render.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    render.texture = viewport.get_texture()
    panel.add_child(render)
    render.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    for id in STATE.CARGO:
        var color: Color = STATE.CARGO[id].color
        var glaze := StandardMaterial3D.new()
        glaze.albedo_color = Color.from_hsv(color.h, minf(.84, color.s * 1.17), color.v * .90)
        glaze.roughness = .40
        glaze.metallic_specular = .34
        glaze.emission_enabled = true
        glaze.emission = color.lightened(.3)
        glaze.emission_energy_multiplier = 0.0
        finishes[id] = glaze
    for i in 3:
        var body := DIE.instantiate() as Node3D
        viewport.add_child(body)
        bodies.append(body)
        var reward := REWARD.new()
        add_child(reward)
        rewards.append(reward)
    for i in 8:
        var tap := AudioStreamPlayer.new()
        add_child(tap)
        taps.append(tap)
    get_viewport().size_changed.connect(_resize)


func _apply_material(model: Node3D, surface_name: String, material: Material) -> void:
    var meshes := model.find_children("*", "MeshInstance3D", true, false)
    if model is MeshInstance3D:
        meshes.append(model)
    for instance: MeshInstance3D in meshes:
        for surface in instance.mesh.get_surface_count():
            if instance.mesh.surface_get_material(surface).resource_name == surface_name:
                instance.set_surface_override_material(surface, material)


func start(cargos: Array[String], values: Array[int], button: Control, destinations: Dictionary = {}) -> void:
    anchor = button
    elapsed = 0.0
    launch_time = 0.0
    thrown.clear()
    active = true
    var count_index := cargos.size() - 1
    var options: Array = casts_by_count[count_index].duplicate()
    if options.size() > 1:
        options.erase(last_cast[count_index])
    var choice: StringName = options[variation.randi_range(0, options.size() - 1)]
    last_cast[count_index] = choice
    clip = CASTS.get_animation(choice)
    contacts = clip.get_meta("contacts")
    cloth_impacts.assign(clip.get_meta("cloth_impacts", PackedVector4Array()))
    cloth_impacts.sort_custom(func(a, b): return a.x < b.x)
    next_impact = 0
    cloth.reset()
    next_contact = 0
    next_voice = 0
    var rests: PackedFloat32Array = clip.get_meta("rest_times")
    launch_time = CAST_DELAY + clip.length / PLAYBACK_SPEED + READ_TIME
    for i in bodies.size():
        bodies[i].visible = false
        rewards[i].reset()
        if i >= cargos.size():
            continue
        var resting := clip.rotation_track_interpolate(i*2+1, clip.length)
        var receipt_time := CAST_DELAY + rests[i] / PLAYBACK_SPEED + .46 + i * .065
        thrown.append({"cargo": cargos[i], "value": values[i], "rest": rests[i],
            "orientation": _orient_faces(resting, values[i]), "revealed": false,
            "delivered": false, "flight_started": false, "receipt_time": receipt_time})
        launch_time = maxf(launch_time, receipt_time + REWARD.ANTICIPATION + REWARD.FLIGHT + .40)
        _apply_material(bodies[i], "CargoGlaze", finishes[cargos[i]])
        rewards[i].configure(cargos[i], STATE.CARGO[cargos[i]].color, destinations.get(cargos[i]), get_parent().camera)
    show()
    viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
    _resize()


func advance(delta: float) -> bool:
    _advance_cloth(delta)
    elapsed += delta
    _play_contacts((elapsed - CAST_DELAY) * PLAYBACK_SPEED)
    # Layout can resample poses at any time. Only the advancing clock consumes
    # presentation events, including frames that cross both event boundaries.
    for i in thrown.size():
        var item := thrown[i]
        var reward := rewards[i]
        if not item.revealed and elapsed >= CAST_DELAY + float(item.rest) / PLAYBACK_SPEED:
            item.revealed = true
            die_settled.emit(item.cargo, item.value)
        if not item.flight_started and elapsed >= float(item.receipt_time):
            item.flight_started = true
            reward.fly_to_ship = reward.target_visible()
        if reward.fly_to_ship and not reward.target_visible():
            reward.fly_to_ship = false
        if not item.delivered and elapsed >= float(item.receipt_time) + REWARD.ANTICIPATION + REWARD.FLIGHT:
            item.delivered = true
            result_delivered.emit(item.cargo, item.value)
    _pose()
    var launch := active and elapsed >= launch_time
    if launch:
        active = false
    if elapsed >= launch_time + RETRACT:
        stop()
    return launch


func stop() -> void:
    active = false
    hide()
    viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED
    for tap in taps:
        tap.stop()
    for reward in rewards:
        reward.reset()
    for glaze in finishes.values():
        glaze.emission_energy_multiplier = 0.0
    cloth.reset()


func _advance_cloth(delta: float) -> void:
    # Sample the moving loads along the same playback clock as the dice.
    # Splitting at 120 Hz keeps impulses ordered even after a slow frame.
    var remaining := minf(delta, maxf(0.0, launch_time + RETRACT - elapsed))
    var time := elapsed
    while remaining > .000001:
        var step := minf(remaining, CLOTH.STEP)
        time += step
        var cast_time := clampf((time - CAST_DELAY) * PLAYBACK_SPEED, 0.0, clip.length)
        while next_impact < cloth_impacts.size() and cloth_impacts[next_impact].x <= cast_time:
            var impact := cloth_impacts[next_impact]
            cloth.impact(Vector2(impact.y, impact.z), impact.w)
            next_impact += 1
        var supports: Array[Vector3] = []
        if time >= CAST_DELAY:
            for i in thrown.size():
                var position := clip.position_track_interpolate(i*2, cast_time)
                var rotation := clip.rotation_track_interpolate(i*2+1, cast_time)
                supports.append(Vector3(position.x, position.z, _support_weight(position, rotation)))
        cloth.advance(step, supports, false)
        remaining -= step
    cloth.publish()


func _support_weight(position: Vector3, rotation: Quaternion) -> float:
    # The bake's effective Jolt box margin is .05 at this 1.25 die size.
    var axes := Basis(rotation)
    var underside := .575 * (absf(axes.x.y) + absf(axes.y.y) + absf(axes.z.y)) + .05
    return 1.0 - smoothstep(.025, .16, position.y - underside)


func _resize() -> void:
    if not visible:
        return
    var screen := get_viewport().get_visible_rect().size
    var width := minf(screen.x * .335, screen.y * .62)
    if screen.y > screen.x:
        width = screen.x * .78
    panel.size = Vector2(width, width / PANEL_ASPECT).round()
    var density := get_viewport().get_final_transform().get_scale().x
    var render_width := clampi(roundi(width * clampf(density, 1.0, 1.6)), 2, 1024)
    viewport.size = Vector2i(render_width, maxi(2,roundi(render_width / PANEL_ASPECT)))
    _pose()


func _pose() -> void:
    var screen := get_viewport().get_visible_rect().size
    var entrance := 1.0 - pow(1.0 - clampf(elapsed/.30, 0, 1), 3.0)
    var retreat := smoothstep(launch_time, launch_time + RETRACT, elapsed)
    var reveal := entrance * (1.0 - retreat)
    panel.position = Vector2(screen.x - panel.size.x * (.985 * reveal),
            anchor.get_global_rect().position.y + panel.size.y*.055 - panel.size.y + (1.0-reveal)*panel.size.y*.12).round()
    var cast_time := clampf((elapsed - CAST_DELAY) * PLAYBACK_SPEED, 0.0, clip.length)
    for i in thrown.size():
        var item := thrown[i]
        var body := bodies[i]
        body.visible = elapsed >= CAST_DELAY
        body.position = clip.position_track_interpolate(i*2, cast_time)
        var rotation := clip.rotation_track_interpolate(i*2+1, cast_time)
        body.position.y += cloth.sample_height(Vector2(body.position.x, body.position.z)) * _support_weight(body.position, rotation)
        body.basis = Basis(rotation * item.orientation).scaled(Vector3.ONE * DIE_SIZE)
        var read_age := elapsed - CAST_DELAY - float(item.rest) / PLAYBACK_SPEED
        var glint := sin(clampf(read_age / .38, 0.0, 1.0) * PI)
        finishes[item.cargo].emission_energy_multiplier = glint * .24
        var source := shot.unproject_position(body.position + Vector3(0, DIE_SIZE * .45, 0))
        source = panel.position + source * panel.size / Vector2(viewport.size)
        rewards[i].sample(elapsed - float(item.receipt_time), source)


# Select one of the 24 rigid symmetries of the cube before it is thrown.
# The same transform labels every frame, including the first collision.
func _orient_faces(resting: Quaternion, value: int) -> Quaternion:
    var local_up := Vector3.UP
    for axis: Vector3 in CUBE_AXES:
        if (resting * axis).y > (resting * local_up).y:
            local_up = axis
    var top := Quaternion(FACE_NORMALS[value-1], local_up)
    var eyes := Vector3.FORWARD if value in [1, 6] else Vector3.UP
    var away := Vector3(-EYE.x, 0, -EYE.z).normalized()
    var best := top
    var best_score := -2.0
    for quarter in 4:
        var orientation := Quaternion(local_up, quarter * PI / 2.0) * top
        var score := (resting * orientation * eyes).dot(away)
        if score > best_score:
            best_score = score
            best = orientation
    return best


func _play_contacts(cast_time: float) -> void:
    while next_contact < contacts.size() and contacts[next_contact].x <= cast_time:
        var hit := contacts[next_contact]
        next_contact += 1
        if hit.w < .48 or cast_time - hit.x > .10:
            continue
        var voice := taps[next_voice]
        next_voice = (next_voice + 1) % taps.size()
        var hard := hit.z >= 0
        voice.stream = CLACK if hard else KNOCK
        var gain := clampf(hit.w / 5.0, .13, 1.0)
        voice.volume_db = linear_to_db(gain) + (-6.0 if hard else -10.0)
        voice.pitch_scale = clampf(1.15 - hit.w * .025 + hit.y * .042, .85, 1.24)
        voice.play()
