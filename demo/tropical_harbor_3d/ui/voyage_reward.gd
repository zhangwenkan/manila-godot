extends Control

const ATLAS = preload("res://demo/tropical_harbor_3d/assets/voyage_dice/cargo_tokens.png")
const CARGO_COLUMN := {"jade": 0, "silk": 1, "ginseng": 2, "nutmeg": 3}
const ANTICIPATION := .14
const FLIGHT := .65
const REACTION := .20

var age := -1.0
var origin := Vector2.ZERO
var destination: Node3D
var world_camera: Camera3D
var color := Color.WHITE
var column := 0
var fly_to_ship := false


static func token_region(atlas_column: int) -> Rect2:
    return Rect2(atlas_column * 256, 0, 256, 256)


func _init() -> void:
    mouse_filter = Control.MOUSE_FILTER_IGNORE
    texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS


func configure(cargo: String, tint: Color, target: Node3D, camera: Camera3D) -> void:
    reset()
    column = CARGO_COLUMN[cargo]
    color = tint
    destination = target
    world_camera = camera


func reset() -> void:
    age = -1.0
    fly_to_ship = false
    destination = null
    world_camera = null
    hide()


func target_visible() -> bool:
    return is_instance_valid(destination) and is_instance_valid(world_camera) and destination.receipt_visible(world_camera)


func sample(time: float, source: Vector2) -> void:
    age = time
    origin = source
    visible = fly_to_ship and age >= 0.0 and age < ANTICIPATION + FLIGHT + REACTION and target_visible()
    if visible:
        queue_redraw()


func _flight_point(progress: float, target: Vector2) -> Vector2:
    var start := origin - Vector2(0, 14)
    var bend := clampf(start.distance_to(target) * .18, 35.0, 110.0)
    var direction := (target - start).normalized()
    return start.bezier_interpolate(start + direction * bend + Vector2(0, -bend),
        target - direction * bend + Vector2(0, -bend * .55), target, pow(progress, 1.4))


func _draw() -> void:
    if not target_visible() or age < 0.0:
        return
    var target := world_camera.unproject_position(destination.receipt_world_position())
    var flight := clampf((age - ANTICIPATION) / FLIGHT, 0.0, 1.0)
    var hit_time := age - ANTICIPATION - FLIGHT
    var cream := Color("fff4d1")
    if hit_time < 0.0:
        var pop := clampf(age / ANTICIPATION, 0.0, 1.0)
        var center := origin - Vector2(0, 14 * sin(pop * PI * .5))
        var width := 48.0 * (1.0 - pow(1.0 - pop, 3.0))
        if age >= ANTICIPATION:
            center = _flight_point(flight, target)
            width = lerpf(48, 14, pow(flight, 3.0))
            for i in range(4, 0, -1):
                var previous := maxf(0.0, flight - i * .035)
                var tail := _flight_point(previous, target)
                var opacity := (1.0 - i / 5.0) * sin(flight * PI) * .62
                draw_circle(tail, 4.0 - i * .55, Color(color.lightened(.45), opacity))
        var burst := clampf(age / .26, 0.0, 1.0)
        draw_arc(origin, 13 + burst * 22, 0, TAU, 32,
            Color(cream, (1.0 - burst) * .58), 1.6, true)
        draw_texture_rect_region(ATLAS, Rect2(center - Vector2.ONE * width * .5, Vector2.ONE * width), token_region(column),
            Color(1, 1, 1, smoothstep(0.0, .045, age)))
    else:
        var fade := 1.0 - hit_time / REACTION
        for i in 3:
            var direction := Vector2.from_angle(-PI * .8 + i * PI * .3)
            var at := target + direction * (6 + hit_time * 32)
            draw_circle(at, 2.0 * fade, Color(cream, fade * .8))
