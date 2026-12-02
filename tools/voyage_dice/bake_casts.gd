extends SceneTree
## Bake in the root Godot project with --headless --fixed-fps 120 --script.
## -- --scan searches launches; -- --write saves the selected native clips.

const TRAY = preload("res://demo/tropical_harbor_3d/assets/voyage_dice/sailcloth_tray.glb")
const OUTPUT := "res://demo/tropical_harbor_3d/assets/voyage_dice/casts.res"
const RATE := 120
const SIDE := 1.25
const AXES := [Vector3.UP, Vector3.DOWN, Vector3.LEFT, Vector3.RIGHT, Vector3.FORWARD, Vector3.BACK]
const SEEDS := [[30, 40, 67, 127], [4, 44, 148, 210], [45, 195, 227, 304]]

class Die extends RigidBody3D:
    var slot := 0
    var start_tick := 0
    var last_touch := {}
    var hits := PackedVector4Array()
    var cloth_hits := PackedVector4Array()
    var first_floor := -1.0

    func _integrate_forces(state: PhysicsDirectBodyState3D) -> void:
        var tick := Engine.get_physics_frames() - start_tick
        var impulses := {}
        var positions := {}
        for j in state.get_contact_count():
            var other := state.get_contact_collider_object(j)
            var id := -1
            if other is Die:
                id = other.slot
                if slot > id:
                    continue
            else:
                var point := state.get_contact_local_position(j)
                if absf(point.x) > 3.43 or absf(point.z) > 1.32:
                    id = -2
            var force := state.get_contact_impulse(j).length()
            impulses[id] = float(impulses.get(id, 0)) + force
            positions[id] = Vector3(positions.get(id, Vector3.ZERO)) + state.get_contact_local_position(j) * force
        for id: int in impulses:
            if tick - int(last_touch.get(id, -100)) > 4 and impulses[id] > .34:
                hits.append(Vector4(float(tick)/RATE, slot, id, impulses[id]))
                if id == -1:
                    var position: Vector3 = positions[id] / float(impulses[id])
                    cloth_hits.append(Vector4(float(tick)/RATE, position.x, position.z, impulses[id]))
                    if first_floor < 0:
                        first_floor = float(tick)/RATE
            last_touch[id] = tick

var library := AnimationLibrary.new()
var debug_folder := "res://.godot/dice-toss-cloth-20261201/"

func _initialize() -> void:
    Engine.physics_ticks_per_second = RATE
    run.call_deferred()

func run() -> void:
    var scan := "--scan" in OS.get_cmdline_user_args()
    var write := "--write" in OS.get_cmdline_user_args()
    if not scan and not write:
        quit(2)
        return
    var cloth := StaticBody3D.new()
    cloth.physics_material_override = PhysicsMaterial.new()
    cloth.physics_material_override.friction = .72
    cloth.physics_material_override.rough = true
    cloth.physics_material_override.bounce = .10
    cloth.physics_material_override.absorbent = true
    root.add_child(cloth)
    var tray := TRAY.instantiate() as Node3D
    cloth.add_child(tray)
    var parts := tray.find_children("*","MeshInstance3D",true,false)
    if tray is MeshInstance3D:
        parts.append(tray)
    for part: MeshInstance3D in parts:
        # A single smooth collision slab supports the finely tessellated canvas.
        # Keep the modeled rim, folds and fasteners as their actual triangle mesh.
        var faces := part.mesh.get_faces()
        var rim_faces := PackedVector3Array()
        for triangle in range(0, faces.size(), 3):
            var a := part.global_transform * faces[triangle]
            var b := part.global_transform * faces[triangle + 1]
            var c := part.global_transform * faces[triangle + 2]
            var top := absf(a.y) < .0001 and absf(b.y) < .0001 and absf(c.y) < .0001
            var bottom := absf(a.y + .027) < .0001 and absf(b.y + .027) < .0001 and absf(c.y + .027) < .0001
            if not top and not bottom:
                rim_faces.append_array(PackedVector3Array([a, b, c]))
        var surface := CollisionShape3D.new()
        var mesh_shape := ConcavePolygonShape3D.new()
        mesh_shape.set_faces(rim_faces)
        surface.shape = mesh_shape
        cloth.add_child(surface)
    var canvas_shape := BoxShape3D.new()
    canvas_shape.size = Vector3(6.56, .04, 2.36)
    canvas_shape.margin = .001
    var canvas_surface := CollisionShape3D.new()
    canvas_surface.shape = canvas_shape
    canvas_surface.position.y = -.02
    cloth.add_child(canvas_surface)
    assert(not parts.is_empty())
    var survey := []
    var failed := false
    for count in [1,2,3]:
        var seeds: Array = range(1,321) if scan else SEEDS[count-1]
        for seed_value: int in seeds:
            var result: Dictionary = await simulate(count,seed_value)
            survey.append(result.report)
            if not scan:
                if not result.valid:
                    push_error("Invalid selected cast: " + str(result.report))
                    failed = true
                else:
                    library.add_animation("%d_%03d" % [count,seed_value], result.animation)
        print("CASTS simulated ",count," dice")
    DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(debug_folder))
    var report_name := "survey.json" if scan else "selected.json"
    var report := FileAccess.open(debug_folder+report_name, FileAccess.WRITE)
    report.store_string(JSON.stringify(survey))
    if write and not failed:
        failed = ResourceSaver.save(library, OUTPUT, ResourceSaver.FLAG_COMPRESS) != OK
        print("BAKED ",library.get_animation_list())
    cloth.queue_free()
    quit(1 if failed else 0)

func make_die(i: int, count: int, rng: RandomNumberGenerator, direction: float) -> Die:
    var die := Die.new()
    die.slot = i
    die.start_tick = Engine.get_physics_frames()
    die.gravity_scale = 1.65
    die.linear_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
    die.angular_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
    die.linear_damp = .20
    die.angular_damp = .55
    die.max_contacts_reported = 16
    die.continuous_cd = true
    var enamel := PhysicsMaterial.new()
    enamel.friction = .59
    enamel.bounce = .54
    die.physics_material_override = enamel
    var shape := BoxShape3D.new()
    shape.size = Vector3.ONE * SIDE
    shape.margin = .1875
    var collision := CollisionShape3D.new()
    collision.shape = shape
    die.add_child(collision)
    var lane := i - (count-1)*.5
    var spacing := 2.32 if count == 3 else 2.42
    var x := lane * spacing if count > 1 else rng.randf_range(-.9,.3)
    var speed := -lane * rng.randf_range(.53,.82) + rng.randf_range(-.13,.16)
    if count == 2:
        speed *= 1.35
    elif count == 1:
        speed = rng.randf_range(.5,1.9)
    die.position = Vector3(direction*x, rng.randf_range(1.02,1.14), rng.randf_range(.03,.21))
    die.rotation = Vector3(rng.randf_range(-.2,.2),rng.randf_range(-1.2,1.2),rng.randf_range(-.2,.2))
    root.add_child(die)
    die.linear_velocity = Vector3(direction*speed,rng.randf_range(6.6,7.25),rng.randf_range(-.28,.10))
    var spin_axis := Vector3(rng.randf_range(.15,.42),rng.randf_range(-.18,.18),rng.randf_range(.82,1.0)).normalized()
    die.angular_velocity = spin_axis * rng.randf_range(12.0,15.4)
    return die

func simulate(count: int, seed_value: int) -> Dictionary:
    var rng := RandomNumberGenerator.new()
    rng.seed = 81729*count + seed_value
    var direction := -1.0 if rng.randi()%2 else 1.0
    var dice: Array[Die] = []
    var tracks: Array[Array] = []
    var initial_velocities := PackedVector3Array()
    for i in count:
        dice.append(make_die(i,count,rng,direction))
        tracks.append([dice[i].transform])
        initial_velocities.append(dice[i].linear_velocity)
    var in_tray := true
    for tick in 420:
        await physics_frame
        if tick%2 == 1:
            for i in count:
                var pose := dice[i].transform
                tracks[i].append(pose)
                if absf(pose.origin.x)>3.27 or absf(pose.origin.z)>1.03 or pose.origin.y < .59:
                    in_tray = false
    var order := range(count)
    order.sort_custom(func(a,b): return dice[a].position.x < dice[b].position.x)
    var hits: Array[Vector4] = []
    var rests := PackedFloat32Array()
    var first_contacts := PackedFloat32Array()
    var apex_times := PackedFloat32Array()
    var apex_heights := PackedFloat32Array()
    var airborne_turns := PackedFloat32Array()
    var cloth_impacts := PackedVector4Array()
    var cloth_dice := PackedInt32Array()
    var launch_positions := PackedVector3Array()
    var launch_velocities := PackedVector3Array()
    var ends := []
    var flat := true
    var gap := 8.0
    var yaw_error := 0.0
    var last_x := -20.0
    for k in count:
        var index: int = order[k]
        var die := dice[index]
        var up: Vector3 = AXES[0]
        for axis: Vector3 in AXES:
            if (die.basis*axis).y > (die.basis*up).y:
                up = axis
        flat = flat and (die.basis*up).y > .9998 and absf(die.position.y-SIDE*.5)<.009
        var best_eye := 0.0
        var away := Vector3(-.53,0,-6.5).normalized()
        for axis: Vector3 in AXES:
            if absf(axis.dot(up))<.01:
                best_eye = maxf(best_eye, (die.basis*axis).dot(away))
        yaw_error = maxf(yaw_error,acos(clampf(best_eye,-1,1)))
        gap = minf(gap,die.position.x-last_x)
        last_x = die.position.x
        ends.append([snappedf(die.position.x,.001),snappedf(die.position.z,.001)])
        var poses := tracks[index]
        first_contacts.append(die.first_floor)
        var apex_index := 0
        for sample in poses.size():
            if poses[sample].origin.y > poses[apex_index].origin.y:
                apex_index = sample
        apex_times.append(apex_index / 60.0)
        apex_heights.append(poses[apex_index].origin.y)
        var rotation_distance := 0.0
        for sample in range(1, mini(poses.size(), ceili(die.first_floor * 60) + 1)):
            var previous: Quaternion = poses[sample - 1].basis.get_rotation_quaternion()
            var current: Quaternion = poses[sample].basis.get_rotation_quaternion()
            rotation_distance += 2 * acos(clampf(absf(previous.dot(current)), 0, 1))
        airborne_turns.append(rotation_distance / TAU)
        launch_positions.append(poses[0].origin)
        launch_velocities.append(initial_velocities[index])
        for impact in die.cloth_hits:
            cloth_impacts.append(impact)
            cloth_dice.append(k)
        var rest := poses.size()-1
        var final := die.quaternion
        while rest>1:
            var p: Transform3D = poses[rest-1]
            if p.origin.distance_to(die.position)>.004 or absf(p.basis.get_rotation_quaternion().dot(final))<.999993:
                break
            rest -= 1
        rests.append(rest / 60.0)
        for hit in die.hits:
            hits.append(Vector4(hit.x,k,order.find(int(hit.z)) if hit.z>=0 else hit.z,hit.w))
        # Remove the sleeping solver's small contact tolerance at the last key.
        var finish: Transform3D = poses[rest]
        finish.origin.y = SIDE*.5
        finish.basis = Basis(Quaternion((die.basis*up).normalized(),Vector3.UP)) * die.basis
        poses[rest] = finish
    hits.sort_custom(func(a,b): return a.x < b.x)
    var links := {}
    var collisions := []
    for hit in hits:
        if hit.z>=0 and hit.w>.82:
            links[Vector2i(mini(int(hit.y),int(hit.z)),maxi(int(hit.y),int(hit.z)))]=true
            collisions.append([snappedf(hit.x,.001),int(hit.y),int(hit.z),snappedf(hit.w,.01)])
    var duration := float(rests[0])
    for t in rests:
        duration=maxf(duration,t)
    var toss := true
    for i in count:
        toss = toss and first_contacts[i] >= .60 and first_contacts[i] <= 1.02 and apex_heights[i] >= 2.15 and apex_heights[i] <= 2.85
    var valid := in_tray and flat and gap>1.45 and duration<=2.65 and links.size()>=count-1 and toss
    var report := {"count":count,"seed":seed_value,"valid":valid,"bounds":in_tray,"flat":flat,
        "gap":gap,"yaw":yaw_error,"duration":duration,"ends":ends,"collisions":collisions,
        "rim_hits":hits.filter(func(h):return h.z == -2 and h.w>1).size(),
        "first_floor":Array(first_contacts), "apex_time":Array(apex_times), "apex_height":Array(apex_heights), "airborne_turns":Array(airborne_turns), "toss":toss,
        "cloth_impacts":Array(cloth_impacts)}
    var animation: Animation
    if valid and "--write" in OS.get_cmdline_user_args():
        animation = Animation.new()
        animation.length = duration
        animation.step = 1.0/60.0
        for k in count:
            var poses := tracks[order[k]]
            var pos := animation.add_track(Animation.TYPE_POSITION_3D)
            var rot := animation.add_track(Animation.TYPE_ROTATION_3D)
            animation.track_set_path(pos,NodePath("Die%d" % k))
            animation.track_set_path(rot,NodePath("Die%d" % k))
            for sample in range(roundi(rests[k]*60)+1):
                var pose: Transform3D = poses[sample]
                animation.position_track_insert_key(pos,sample/60.0,pose.origin)
                animation.rotation_track_insert_key(rot,sample/60.0,pose.basis.get_rotation_quaternion())
        animation.set_meta("rest_times",rests)
        animation.set_meta("contacts",PackedVector4Array(hits))
        animation.set_meta("first_floor_contacts",first_contacts)
        animation.set_meta("apex_times",apex_times)
        animation.set_meta("apex_heights",apex_heights)
        animation.set_meta("launch_positions",launch_positions)
        animation.set_meta("launch_velocities",launch_velocities)
        animation.set_meta("cloth_impacts",cloth_impacts)
        animation.set_meta("cloth_dice",cloth_dice)
    for die in dice:
        root.remove_child(die)
        die.free()
    return {"report":report,"valid":valid,"animation":animation}
