extends Node3D

const ROUTE = preload("res://demo/tropical_harbor_3d/fleet/harbor_route.gd")
var scenic_route := false
var reference_art := false
var route_progress := 0.0
var route_from := 0.0
var route_to := 0.0
var route_elapsed := 0.0
var route_duration := 1.0
var route_travelling := false


const GEOMETRY = preload("res://demo/tropical_harbor_3d/ships/cargo_factory.gd")
const STATE = preload("res://demo/tropical_harbor_3d/fleet/fleet_state.gd")
const BOAT = preload("res://demo/tropical_harbor_3d/assets/fleet_boat_mcp.glb")
# Replacement models use feet at Y=0 and face -Z; these are maximum body envelopes.
const PAWN_SIZE := Vector3(0.42, 0.90, 0.38)
const DECK_HEIGHT := 0.28
const SLOT_POINTS := [Vector3(-0.48, DECK_HEIGHT, -0.67), Vector3(0.48, DECK_HEIGHT, -0.67),
    Vector3(-0.48, DECK_HEIGHT, 0.67), Vector3(0.48, DECK_HEIGHT, 0.67)]
const SUPPORTS := [Vector3(0, 0, -2.05), Vector3(0, 0, 2.05), Vector3(-0.72, 0, 0),
    Vector3(0.72, 0, 0), Vector3(0, 0, 0)]
const RECEIPT_DURATION := .84

var ship_id := -1
var cargo_id := ""
var slot_roots: Array[Node3D] = []
var slot_areas: Array[Area3D] = []
var indicators: Array[Node3D] = []
var pawn_roots: Array[Node3D] = []
var selected := false
var wake := 0.0
var moving := false
var docking := false
var waypoints: Array[Vector3] = []
var selected_slot := -1
var hull_area: Area3D
var cargo_root: Node3D
var wave_sample: Callable
var receipt_age := -1.0
var receipt_pending := false
var receipt_water_origin := Vector2.ZERO
var receipt_water_stern := Vector2.DOWN
var _receipt_point := Vector3.ZERO
var _receipt_bob := 0.0
var _receipt_materials: Array[Dictionary] = []


func place_on_route(progress: float) -> void:
    clear_dice_receipt()
    scenic_route = true
    route_progress = progress
    route_travelling = false
    waypoints.clear()
    position = ROUTE.point(ship_id, progress)
    rotation.y = ROUTE.heading(ship_id, progress)


func sail_route(progress: float, duration: float) -> void:
    route_from = route_progress
    route_to = progress
    route_elapsed = 0.0
    route_duration = duration
    route_travelling = not is_equal_approx(route_from, route_to)
    if route_travelling:
        waypoints.assign([ROUTE.point(ship_id, progress)])


func _advance_route(delta: float, time_: float) -> void:
    moving = route_travelling
    if route_travelling:
        route_elapsed = minf(route_elapsed + delta, route_duration)
        var phase := smoothstep(0, 1, route_elapsed / route_duration)
        route_progress = lerpf(route_from, route_to, phase)
        position = ROUTE.point(ship_id, route_progress)
        rotation.y = ROUTE.heading(ship_id, route_progress)
        if route_elapsed >= route_duration:
            route_travelling = false
            waypoints.clear()
    wake = move_toward(wake, 1.0 if route_travelling else 0.0, delta * 1.4)
    _float_on_water(time_)

func build(data: Dictionary) -> void:
    ship_id = data.ship_id
    cargo_id = data.cargo_id
    name = "Ship%d" % ship_id
    var hull := (load("res://demo/tropical_harbor_3d/assets/reference/boat.glb") as PackedScene).instantiate() if reference_art else BOAT.instantiate()
    add_child(hull)
    if not reference_art:
        _tune_boat_wood(hull)
    cargo_root = (load("res://demo/tropical_harbor_3d/assets/reference/cargo_" + cargo_id + ".glb") as PackedScene).instantiate() if reference_art else GEOMETRY.make(cargo_id)
    cargo_root.position = Vector3.ZERO if reference_art else Vector3(0, DECK_HEIGHT, 0)
    add_child(cargo_root)
    _prepare_receipt_materials(hull)
    hull_area = _area(self, Vector3(0, 0.30, 0), Vector3(1.9, 0.65, 4.7), 1, -1)
    var flag_mat := StandardMaterial3D.new()
    flag_mat.albedo_color = STATE.CARGO[cargo_id].color
    if not reference_art:
        GEOMETRY.box(self, Vector3(0.14, 0.97, 1.91), Vector3(0.26, 0.16, 0.018), flag_mat)
    for i in data.slots.size():
        var anchor := Node3D.new()
        anchor.name = "CrewAnchor%d" % i
        anchor.position = SLOT_POINTS[i]
        if reference_art:
            anchor.position = Vector3(-.62 if i % 2 == 0 else .62, .45, -.55 if i < 2 else .52)
        add_child(anchor)
        slot_roots.append(anchor)
        var pawn := Node3D.new()
        pawn.name = "PawnRoot"
        anchor.add_child(pawn)
        pawn_roots.append(pawn)
        var marker := Node3D.new()
        marker.name = "Vacancy"
        anchor.add_child(marker)
        var ring := TorusMesh.new()
        ring.inner_radius = 0.15
        ring.outer_radius = 0.19
        ring.rings = 20
        ring.ring_segments = 8
        GEOMETRY.mesh(marker, ring, Vector3(0, 0.025, 0), GEOMETRY.material("f4d79c"))
        var label := Label3D.new()
        label.text = str(i + 1)
        label.font_size = 48
        label.pixel_size = 0.004
        label.position = Vector3(0, 0.23, 0)
        label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
        label.modulate = Color("fff0c4")
        marker.add_child(label)
        indicators.append(marker)
        slot_areas.append(_area(anchor, Vector3(0, 0.23, 0), Vector3(0.46, 0.48, 0.46), 0, i))
    sync_crew(data)
    set_selected(false)


func _area(parent: Node3D, at: Vector3, size_: Vector3, layer: int, slot_id: int) -> Area3D:
    var area := Area3D.new()
    area.position = at
    area.collision_layer = layer
    area.collision_mask = 0
    area.set_meta("ship_id", ship_id)
    area.set_meta("slot_id", slot_id)
    parent.add_child(area)
    var collision := CollisionShape3D.new()
    var shape := BoxShape3D.new()
    shape.size = size_
    collision.shape = shape
    area.add_child(collision)
    return area


func sync_crew(data: Dictionary) -> void:
    for i in pawn_roots.size():
        var pawn := pawn_roots[i]
        var owner: int = data.slots[i].owner
        if pawn.get_meta("owner", -2) == owner:
            continue
        for child in pawn.get_children():
            pawn.remove_child(child)
            child.queue_free()
        pawn.set_meta("owner", owner)
        if owner < 0:
            continue
        var coat := StandardMaterial3D.new()
        coat.albedo_color = STATE.PLAYER_COLORS[owner % STATE.PLAYER_COLORS.size()]
        var skin := GEOMETRY.material("d7aa7e")
        var dark := GEOMETRY.material("514436")
        for side in [-1, 1]:
            GEOMETRY.box(pawn, Vector3(side * 0.075, 0.13, 0), Vector3(0.105, 0.25, 0.13), dark)
            var arm := GEOMETRY.cylinder(pawn, Vector3(side * 0.155, 0.43, 0), 0.035, 0.27, coat)
            arm.rotation.z = side * 0.12
        GEOMETRY.cylinder(pawn, Vector3(0, 0.43, 0), 0.13, 0.32, coat, 0.11)
        GEOMETRY.sphere(pawn, Vector3(0, 0.69, -0.005), Vector3(0.23, 0.25, 0.22), skin)
        GEOMETRY.cylinder(pawn, Vector3(0, 0.81, 0), 0.15, 0.035, dark)
        GEOMETRY.cylinder(pawn, Vector3(0, 0.855, 0), 0.10, 0.07, coat)
    set_selected(selected)


func set_selected(value: bool, slot: int = -1) -> void:
    selected = value
    selected_slot = slot
    for i in indicators.size():
        indicators[i].visible = selected and int(pawn_roots[i].get_meta("owner", -1)) == -1
        indicators[i].scale = Vector3.ONE * (1.15 if selected_slot == i else 1.0)
        slot_areas[i].collision_layer = 2 if selected else 0


func travel_to(target: Vector3, arrived: bool) -> void:
    waypoints.clear()
    docking = arrived
    if Vector3(position.x, 0, position.z).distance_to(target) < .01:
        return
    if arrived:
        # Change berth lanes outside the left bridge tip, then enter parallel
        # to the bridge. Turning in place below keeps the stern clear as well.
        waypoints.append(Vector3(position.x, 0, STATE.LAYOUT.DOCK_ENTRY_Z))
        if absf(position.x - target.x) > .01:
            waypoints.append(Vector3(target.x, 0, STATE.LAYOUT.DOCK_ENTRY_Z))
    waypoints.append(target)


func advance(delta: float, time_: float) -> void:
    if scenic_route:
        _advance_route(delta, time_)
        _advance_dice_receipt(delta)
        return
    moving = not waypoints.is_empty()
    var wake_target := 0.0
    if moving:
        var target := waypoints[0]
        var flat := Vector3(position.x, 0, position.z)
        var direction := target - flat
        var speed := 2.0
        if direction.length_squared() > 0.000001:
            var heading := atan2(-direction.x, -direction.z)
            rotation.y = rotate_toward(rotation.y, heading, delta * deg_to_rad(75.0))
            # Slow into a large turn instead of sliding at full speed while
            # the bow still points away from the destination.
            var alignment := cos(angle_difference(rotation.y, heading))
            speed *= lerpf(0.15, 1.0, smoothstep(0.1, 0.9, alignment))
            if docking and absf(angle_difference(rotation.y, heading)) > deg_to_rad(2.0):
                speed = 0.0
        var next := flat.move_toward(target, delta * speed)
        position.x = next.x
        position.z = next.z
        wake_target = speed / 2.0
        if next.distance_to(target) < 0.001:
            waypoints.pop_front()
    elif position.z < -11.0:
        rotation.y = lerp_angle(rotation.y, 0, minf(1, delta * 4))
    wake = move_toward(wake, wake_target, delta * 0.8)
    _float_on_water(time_)
    _advance_dice_receipt(delta)


func _float_on_water(time_: float) -> void:
    # This replaces the previous frame's water height and receipt offset.
    _receipt_bob = 0.0
    if not wave_sample.is_valid():
        position.y = sin(time_ * 1.1 + ship_id * 1.8) * 0.034
        rotation.z = sin(time_ * 0.92 + ship_id) * 0.012
        rotation.x = sin(time_ * 0.77 + ship_id + 0.7) * 0.009
        return
    var yaw := Basis(Vector3.UP, rotation.y)
    var origin := Vector3(position.x, 0.0, position.z)
    var heights: Array[float] = []
    for local in SUPPORTS:
        var world: Vector3 = origin + yaw * local
        heights.append(float(wave_sample.call(world.x, world.z, time_)))
    position.y = (heights[0] + heights[1] + heights[2] + heights[3] + heights[4]) * 0.17
    rotation.x = clampf(atan2(heights[0] - heights[1], 4.1) * 0.55, -0.04, 0.04)
    rotation.z = clampf(atan2(heights[2] - heights[3], 1.44) * 0.55, -0.05, 0.05)


func _prepare_receipt_materials(hull: Node3D) -> void:
    var copies := {}
    var bounds := AABB()
    var has_bounds := false
    for owner_root: Node3D in [cargo_root, hull]:
        var parts := owner_root.find_children("*", "MeshInstance3D", true, false)
        if owner_root is MeshInstance3D:
            parts.append(owner_root)
        for part: MeshInstance3D in parts:
            if owner_root == cargo_root:
                var local_transform := global_transform.affine_inverse() * part.global_transform
                var part_bounds: AABB = local_transform * part.get_aabb()
                bounds = bounds.merge(part_bounds) if has_bounds else part_bounds
                has_bounds = true
            for surface in part.mesh.get_surface_count():
                var source := part.get_active_material(surface) as StandardMaterial3D
                if source == null or (owner_root == hull and not "deck" in source.resource_name.to_lower()):
                    continue
                if not copies.has(source):
                    var material := source.duplicate() as StandardMaterial3D
                    copies[source] = material
                    _receipt_materials.append({"material": material,
                        "enabled": source.emission_enabled, "color": source.emission,
                        "energy": source.emission_energy_multiplier})
                part.set_surface_override_material(surface, copies[source])
    if has_bounds:
        _receipt_point = bounds.get_center()
        _receipt_point.y = bounds.end.y + .04


func prepare_dice_receipt() -> void:
    clear_dice_receipt()


func receive_dice_result() -> void:
    clear_dice_receipt()
    receipt_age = 0.0
    receipt_water_origin = Vector2(global_position.x, global_position.z)
    receipt_water_stern = Vector2(global_basis.z.x, global_basis.z.z).normalized()
    _set_receipt_emission(.30)


func clear_dice_receipt() -> void:
    position.y -= _receipt_bob
    _receipt_bob = 0.0
    receipt_age = -1.0
    receipt_pending = false
    for entry in _receipt_materials:
        var material: StandardMaterial3D = entry.material
        material.emission_enabled = entry.enabled
        material.emission = entry.color
        material.emission_energy_multiplier = entry.energy


func receipt_world_position() -> Vector3:
    return to_global(_receipt_point)


func receipt_visible(view: Camera3D) -> bool:
    if not is_visible_in_tree() or not is_instance_valid(view):
        return false
    var point := receipt_world_position()
    return not view.is_position_behind(point) and view.get_viewport().get_visible_rect().grow(-24).has_point(view.unproject_position(point))


func _advance_dice_receipt(delta: float) -> void:
    if receipt_age < 0.0:
        return
    receipt_age += delta
    if receipt_age >= RECEIPT_DURATION:
        clear_dice_receipt()
        return
    var finish := 1.0 - smoothstep(.62, RECEIPT_DURATION, receipt_age)
    _receipt_bob = -.145 * sin(receipt_age * TAU / .56) * exp(-receipt_age * 4.3) * finish
    position.y += _receipt_bob
    _set_receipt_emission(.30 * exp(-receipt_age * 5.0) * finish)


func _set_receipt_emission(strength: float) -> void:
    var tint: Color = STATE.CARGO[cargo_id].color.lightened(.18)
    for entry in _receipt_materials:
        var material: StandardMaterial3D = entry.material
        material.emission_enabled = true
        material.emission = tint
        material.emission_energy_multiplier = float(entry.energy) + strength if entry.enabled else strength


func _tune_boat_wood(root: Node) -> void:
    var tuned: Dictionary = {}
    for item in root.find_children("*", "MeshInstance3D", true, false):
        var mesh := item as MeshInstance3D
        if mesh.mesh == null:
            continue
        for surf in mesh.mesh.get_surface_count():
            var src := mesh.get_active_material(surf)
            if src == null or not (src is StandardMaterial3D):
                continue
            if not tuned.has(src):
                var wood := (src as StandardMaterial3D).duplicate() as StandardMaterial3D
                wood.vertex_color_use_as_albedo = false
                var authored_surface := src.resource_name.begins_with("SP13_")
                if not authored_surface:
                    wood.metallic = 0.0
                # Authored roughness maps contain absolute local surface values.
                wood.roughness = 1.0 if wood.roughness_texture != null else 0.90
                if not authored_surface:
                    wood.metallic_specular = 0.2
                wood.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
                if not authored_surface:
                    wood.albedo_color = Color.WHITE
                tuned[src] = wood
            mesh.set_surface_override_material(surf, tuned[src])


func envelope_points() -> Array[Vector3]:
    var result: Array[Vector3] = []
    for x in [-1.0, 1.0]:
        for y in [-0.35, 2.2 if reference_art else DECK_HEIGHT + PAWN_SIZE.y + 0.05]:
            for z in [-2.5, 2.5]:
                result.append(to_global(Vector3(x, y, z)))
    return result
