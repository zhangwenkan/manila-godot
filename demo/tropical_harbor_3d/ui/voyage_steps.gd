extends Control

const NUMBER_FONT = preload("res://demo/tropical_harbor_3d/ui/fonts/BarlowCondensed-SemiBoldItalic.ttf")
const STOP_HOLD := .9
const FADE_TIME := .35
const FONT_SIZE := 66
const PLUS_SIZE := 44
const OUTLINE_SIZE := 6
const INK := Color("1f404b")
const CREAM := Color("fff5da")
const MARKER_SIZE := Vector2(128, 128)
const POP_END := .60
const ARC_START := .095
const ARC_END := .50
const ARC_CURVES := [
    [Vector2(-44, 8), Vector2(-57, 0), Vector2(-60, -12), Vector2(-49, -20)],
    [Vector2(44, 20), Vector2(58, 15), Vector2(61, 3), Vector2(54, -7)],
    [Vector2(-53, 7), Vector2(-63, 0), Vector2(-65, -8), Vector2(-60, -13)],
    [Vector2(55, 23), Vector2(64, 17), Vector2(66, 9), Vector2(63, 4)]]

var harbor: Node3D
var entries: Array[Dictionary] = []
var lettering := FontVariation.new()


func _ready() -> void:
    mouse_filter = Control.MOUSE_FILTER_IGNORE
    texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
    lettering.base_font = NUMBER_FONT
    hide()


func prepare(ships: Array[Node3D], state_ships: Array[Dictionary], starts: PackedInt32Array) -> void:
    clear()
    for i in ships.size():
        var steps := int(state_ships[i].progress) - starts[i]
        if steps <= 0:
            continue
        entries.append({"ship": ships[i], "value": int(state_ships[i].last_die), "steps": steps,
            "age": -1.0, "finish_age": 0.0, "rect": Rect2(), "anchor": Vector2.ZERO,
            "shown": false, "positions": number_positions(steps)})


func clear() -> void:
    entries.clear()
    hide()


func deliver(ship: Node3D) -> void:
    for entry in entries:
        if entry.ship == ship and float(entry.age) < 0.0:
            entry.age = 0.0
            return


func advance(delta: float) -> void:
    var occupied: Array[Rect2] = []
    for entry in entries:
        var ship: Node3D = entry.ship
        entry.shown = is_instance_valid(ship) and float(entry.age) >= 0.0 \
            and float(entry.finish_age) < STOP_HOLD + FADE_TIME \
            and not harbor.arrival_transition and ship.receipt_visible(harbor.camera)
        if not entry.shown:
            continue
        entry.age += delta
        var travelling: bool = harbor.is_casting() or ship.route_travelling or not ship.waypoints.is_empty() \
            or ship.ship_id in harbor.sailing_ships or ship.ship_id in harbor.pending_berths
        if not travelling:
            entry.finish_age += delta
        if float(entry.finish_age) >= STOP_HOLD + FADE_TIME:
            entry.shown = false
            continue
        entry.anchor = harbor.camera.unproject_position(ship.receipt_world_position())
        entry.rect = _place_marker(entry.anchor, MARKER_SIZE, occupied)
        occupied.append(entry.rect)
    visible = not occupied.is_empty()
    if visible:
        queue_redraw()


func _place_marker(anchor: Vector2, marker_size: Vector2, occupied: Array[Rect2]) -> Rect2:
    var above := Vector2(-marker_size.x * .5, -marker_size.y - 18)
    var offsets := [above]
    for other in occupied:
        offsets.append(Vector2(other.end.x + 10 - anchor.x, above.y))
        offsets.append(Vector2(other.position.x - marker_size.x - 10 - anchor.x, above.y))
    offsets.append_array([
        Vector2(-marker_size.x * .5, -marker_size.y * 2 - 38),
        Vector2(-marker_size.x - 24, -marker_size.y * .5),
        Vector2(24, -marker_size.y * .5), Vector2(-marker_size.x * .5, 28)])
    # Near an edge, clamping can collapse several preferred positions together.
    for other in occupied:
        offsets.append(Vector2(-marker_size.x * .5, other.end.y + 10 - anchor.y))
        offsets.append(Vector2(-marker_size.x * .5, other.position.y - marker_size.y - 10 - anchor.y))
    var viewport_size := get_viewport_rect().size
    var nearest := INF
    var preferred := anchor + above
    var result := Rect2(Vector2(clampf(preferred.x, 12, maxf(12, viewport_size.x - marker_size.x - 12)),
        clampf(preferred.y, 12, maxf(12, viewport_size.y - marker_size.y - 12))), marker_size)
    for offset: Vector2 in offsets:
        var at := anchor + offset
        at.x = clampf(at.x, 12, maxf(12, viewport_size.x - marker_size.x - 12))
        at.y = clampf(at.y, 12, maxf(12, viewport_size.y - marker_size.y - 12))
        var candidate := Rect2(at, marker_size)
        var intersects := false
        for other in occupied:
            intersects = intersects or candidate.grow(6).intersects(other)
        var distance := at.distance_squared_to(preferred)
        if not intersects and distance < nearest:
            result = candidate
            nearest = distance
    return result


func caption(entry: Dictionary) -> String:
    return "+%d" % int(entry.steps)


func detail(_entry: Dictionary) -> String:
    return ""


func sample_pose(age: float) -> Dictionary:
    var pose := {"scale": Vector2.ONE, "rotation": -.044, "offset": Vector2.ZERO}
    if age >= POP_END:
        return pose
    if age < .065:
        var phase := clampf(age / .065, 0.0, 1.0)
        pose.scale = Vector2(.82, .68).lerp(Vector2(1.04, .86), phase)
        pose.offset = Vector2(0, 5)
    elif age < .15:
        var phase := 1.0 - pow(1.0 - (age - .065) / .085, 3.0)
        pose.scale = Vector2(1.04, .86).lerp(Vector2.ONE * 1.15, phase)
        pose.offset = Vector2(0, lerpf(5, -5, phase))
    else:
        var time := age - .15
        var decay := exp(-time * 10.0)
        var wave := time * TAU / .26
        var size_ := 1.0 + .15 * decay * cos(wave)
        var squash := .035 * decay * sin(wave)
        pose.scale = Vector2(size_ + squash, size_ - squash)
        pose.offset = Vector2(0, -5 * decay * cos(wave))
        pose.rotation += .035 * decay * sin(wave)
    return pose


func _opacity(entry: Dictionary) -> float:
    return smoothstep(0.0, .035, float(entry.age)) \
        * (1.0 - smoothstep(STOP_HOLD, STOP_HOLD + FADE_TIME, float(entry.finish_age)))


func number_positions(value: int) -> Dictionary:
    var plus_width := lettering.get_string_size("+", HORIZONTAL_ALIGNMENT_LEFT, -1, PLUS_SIZE).x
    var number_width := lettering.get_string_size(str(value), HORIZONTAL_ALIGNMENT_LEFT, -1, FONT_SIZE).x
    var left := -(plus_width + 2 + number_width) * .5
    return {"plus": Vector2(left, 14), "number": Vector2(left + plus_width + 2, 23)}


func _draw() -> void:
    for entry in entries:
        if not entry.shown:
            continue
        var age := float(entry.age)
        var alpha := _opacity(entry)
        var box: Rect2 = entry.rect
        var anchor: Vector2 = entry.anchor
        var center := box.get_center()
        var pose := sample_pose(age)
        var tail: Vector2 = center + pose.offset + (anchor - center).normalized() * 31 * pose.scale.y
        draw_line(tail, anchor, Color(CREAM, alpha * .20), .7, true)
        if age >= ARC_START and age < ARC_END:
            _draw_arcs(center + pose.offset, age, alpha)
        draw_set_transform(center + pose.offset, pose.rotation, pose.scale)
        _draw_lettering(entry.positions.plus, "+", PLUS_SIZE, alpha)
        _draw_lettering(entry.positions.number, str(entry.steps), FONT_SIZE, alpha)
        draw_set_transform(Vector2.ZERO)


func _draw_lettering(at: Vector2, text: String, font_size: int, alpha: float) -> void:
    draw_string_outline(lettering, at, text, HORIZONTAL_ALIGNMENT_LEFT,
        -1, font_size, OUTLINE_SIZE, Color(INK, alpha))
    draw_string(lettering, at, text, HORIZONTAL_ALIGNMENT_LEFT,
        -1, font_size, Color(CREAM, alpha))


func _draw_arcs(center: Vector2, age: float, alpha: float) -> void:
    var progress := (age - ARC_START) / (ARC_END - ARC_START)
    var opacity := alpha * smoothstep(0.0, .12, progress) * (1.0 - smoothstep(.28, 1.0, progress))
    draw_set_transform(center)
    for index in ARC_CURVES.size():
        var curve: Array = ARC_CURVES[index]
        var points := PackedVector2Array()
        for sample_index in 25:
            var t := float(sample_index) / 24.0
            var point: Vector2 = curve[0].bezier_interpolate(curve[1], curve[2], curve[3], t) * .91
            point.x += signf(point.x) * progress * 2.0
            points.append(point)
        var width := 1.7 if index < 2 else .9
        var color := Color(Color("eef6dc"), opacity * (.82 if index < 2 else .32))
        draw_polyline(points, color, width, true)
        draw_circle(points[0], width * .5, color, true, -1, true)
        draw_circle(points[-1], width * .5, color, true, -1, true)
    draw_set_transform(Vector2.ZERO)
