extends RefCounted
## A pinned, damped membrane for the tray's small vertical fabric motions.
## The baked rigid trajectories supply contact impulses and distributed loads.

const COLUMNS := 41
const ROWS := 17
const HALF_SIZE := Vector2(3.28, 1.18)
const STEP := 1.0 / 120.0
const TENSION := 2.20
const RESTORING := 105.0
const DAMPING := 14.0
const LOAD := 10.0
const IMPULSE_SCALE := .44
const FOOTPRINT := .86
const EDGE_BLEND := .35
const LIMIT := .245

var height := PackedFloat32Array()
var velocity := PackedFloat32Array()
var acceleration := PackedFloat32Array()
var pressure := PackedFloat32Array()
var displacement := PackedFloat32Array()
var coordinates := PackedVector2Array()
var edge_weight := PackedFloat32Array()
var image := Image.create(COLUMNS, ROWS, false, Image.FORMAT_RGBAH)
var texture: ImageTexture
var accumulator := 0.0
var spacing := Vector2(HALF_SIZE.x * 2.0 / (COLUMNS - 1), HALF_SIZE.y * 2.0 / (ROWS - 1))


func _init() -> void:
    var count := COLUMNS * ROWS
    height.resize(count)
    velocity.resize(count)
    acceleration.resize(count)
    pressure.resize(count)
    displacement.resize(count)
    edge_weight.resize(count)
    coordinates.resize(count)
    for row in ROWS:
        for column in COLUMNS:
            var index := row * COLUMNS + column
            var point := Vector2(column, row) * spacing - HALF_SIZE
            coordinates[index] = point
            var edge_distance := HALF_SIZE - point.abs()
            edge_weight[index] = smoothstep(0.0, EDGE_BLEND, edge_distance.x) * smoothstep(0.0, EDGE_BLEND, edge_distance.y)
    reset()


func apply(target: ShaderMaterial) -> void:
    if texture == null:
        texture = ImageTexture.create_from_image(image)
    target.set_shader_parameter("cloth_enabled", true)
    target.set_shader_parameter("cloth_field", texture)
    target.set_shader_parameter("cloth_half_size", HALF_SIZE)
    target.set_shader_parameter("cloth_grid_size", Vector2(COLUMNS, ROWS))


func reset() -> void:
    height.fill(0.0)
    velocity.fill(0.0)
    acceleration.fill(0.0)
    pressure.fill(0.0)
    displacement.fill(0.0)
    accumulator = 0.0
    image.fill(Color(0, 0, 0, 1))
    if texture != null:
        texture.update(image)


func impact(position: Vector2, impulse: float) -> void:
    if impulse <= 0.0 or not Rect2(-HALF_SIZE, HALF_SIZE * 2.0).has_point(position):
        return
    # An impulse changes membrane velocity. The fabric and its neighbours
    # then relax through the same damped equation as the continuing load.
    var kick := minf(impulse * IMPULSE_SCALE, 4.0)
    for row in range(1, ROWS - 1):
        for column in range(1, COLUMNS - 1):
            var index := row * COLUMNS + column
            velocity[index] -= kick * _footprint(coordinates[index] - position) * edge_weight[index]


func advance(delta: float, supports: Array[Vector3], update_surface := true) -> void:
    pressure.fill(0.0)
    for support in supports:
        var weight := clampf(support.z, 0.0, 1.0)
        if weight <= 0.0:
            continue
        var location := Vector2(support.x, support.y)
        for index in pressure.size():
            pressure[index] -= LOAD * weight * _footprint(coordinates[index] - location)
    # After two seconds at a fixed load this heavily damped surface has
    # converged. Bound catch-up work after a debugger pause or long stall.
    accumulator += clampf(delta, 0.0, 2.0)
    var inverse_dx2 := 1.0 / (spacing.x * spacing.x)
    var inverse_dz2 := 1.0 / (spacing.y * spacing.y)
    while accumulator + .0000001 >= STEP:
        for row in range(1, ROWS - 1):
            for column in range(1, COLUMNS - 1):
                var index := row * COLUMNS + column
                var laplacian := (height[index-1] + height[index+1] - 2.0 * height[index]) * inverse_dx2
                laplacian += (height[index-COLUMNS] + height[index+COLUMNS] - 2.0 * height[index]) * inverse_dz2
                acceleration[index] = TENSION * laplacian - RESTORING * height[index] - DAMPING * velocity[index] + pressure[index]
        for index in height.size():
            velocity[index] += acceleration[index] * STEP
            height[index] += velocity[index] * STEP
        accumulator -= STEP
    if update_surface:
        publish()


func sample_height(position: Vector2) -> float:
    var grid := (position + HALF_SIZE) / spacing
    grid = grid.clamp(Vector2.ZERO, Vector2(COLUMNS - 1, ROWS - 1))
    var x := mini(int(grid.x), COLUMNS - 2)
    var z := mini(int(grid.y), ROWS - 2)
    var index := z * COLUMNS + x
    var a := lerpf(displacement[index], displacement[index+1], grid.x - x)
    var b := lerpf(displacement[index+COLUMNS], displacement[index+COLUMNS+1], grid.x - x)
    return lerpf(a, b, grid.y - z)


func _footprint(offset: Vector2) -> float:
    return exp(-offset.length_squared() / (2.0 * FOOTPRINT * FOOTPRINT))


func publish() -> void:
    for index in height.size():
        displacement[index] = LIMIT * tanh(height[index] / LIMIT) * edge_weight[index]
    for row in ROWS:
        for column in COLUMNS:
            var index := row * COLUMNS + column
            var slope := Vector2.ZERO
            if column > 0 and column < COLUMNS - 1 and row > 0 and row < ROWS - 1:
                slope.x = (displacement[index+1] - displacement[index-1]) / (2.0 * spacing.x)
                slope.y = (displacement[index+COLUMNS] - displacement[index-COLUMNS]) / (2.0 * spacing.y)
            image.set_pixel(column, row, Color(displacement[index], slope.x, slope.y, 1))
    if texture != null:
        texture.update(image)
