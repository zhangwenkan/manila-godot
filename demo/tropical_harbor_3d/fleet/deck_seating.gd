extends RefCounted
## Shared physical seats keep dealing and turn order aligned with the visible cast.

const MAX_PLAYERS := 4
const LI_LEFT_NEAR_TURN := 5.0 * PI / 180.0
const LAKAN_LEFT_FAR_TURN := -12.0 * PI / 180.0
const CHARACTER_ORDER := ["Kage", "Lakan Bautista", "Li Yunlong", "Izefia"]
const CLOCKWISE := ["jack", "left_near", "left_far", "right_far", "right_near", "right"]
const POSITIONS := {
	"jack": Vector3(1.04, 0, 1.53), "right": Vector3(1.86, 0, -.10),
	"left_far": Vector3(-1.80, 0, -.90), "left_near": Vector3(-2.15, 0, .70),
	"right_far": Vector3(1.65, 0, -1.55), "right_near": Vector3(1.95, 0, .20)
}
const MODELS := {
	"Jack": {"file": "jack", "node": "Jack", "height": 1.12, "scale": 2.28,
		"origin": Vector3(1.04, 0, 1.53), "yaw": -.7853982},
	"Carmen": {"file": "carmen", "node": "Carmen", "height": 1.18, "scale": 2.35,
		"origin": Vector3(1.86, 0, -.10), "yaw": -2.268928},
	"Lakan Bautista": {"file": "lakan", "node": "Lakan", "height": 1.0714, "scale": 2.14,
		"origin": Vector3(-1.26, 0, -1.57), "yaw": -50.0 * PI / 180.0},
	"Li Yunlong": {"file": "liyunlong", "node": "LiYunlong", "height": 1.12967944, "scale": 2.3021854,
		"origin": Vector3(.71, 0, -1.67), "yaw": 2.74016693},
	"Izefia": {"file": "izefia", "node": "Izefia", "height": 1.1032, "scale": 2.25,
		"origin": Vector3(-1.92, 0, .12), "yaw": 245.0 * PI / 180.0},
	"Kage": {"file": "kage", "node": "Kage", "height": 1.129063, "scale": 2.2987351,
		"origin": Vector3(-1.16017497, 0, 1.53986847), "yaw": 35.0 * PI / 180.0}
}


static func assign(players: Array) -> Dictionary:
	var present: Array[String] = []
	for player in players.slice(0, MAX_PLAYERS):
		present.append(player.character_id)
	var seats := {}
	if "Jack" in present:
		seats["Jack"] = "jack"
	if "Carmen" in present:
		seats["Carmen"] = "right"
	# Both fixed seats are on the right. Fill the left pair first, then the
	# available right flank; nobody is assigned to the arc directly behind the box.
	# Kage needs the farther left flank so his hood does not cover his face.
	var open_slots := ["left_far", "left_near"]
	if "Jack" not in present:
		open_slots.append("right_far")
	if "Carmen" not in present:
		open_slots.append("right_near")
	for id in CHARACTER_ORDER:
		if id not in present:
			continue
		seats[id] = open_slots.pop_front()
	return seats


static func model_path(id: String) -> String:
	return "res://demo/tropical_harbor_3d/assets/auction/" + MODELS[id].file + ".glb"


static func position_for(id: String, slot: String) -> Vector3:
	var position_: Vector3 = POSITIONS[slot]
	if id == "Li Yunlong":
		# His fitted hands rest on the circular tabletop at the original radius.
		position_ = position_.normalized() * MODELS[id].origin.length()
		if slot == "left_near":
			position_ = position_.rotated(Vector3.UP, LI_LEFT_NEAR_TURN)
		if slot == "right_far":
			# Leave room for Carmen's sleeve while keeping both hands over the rim.
			position_ = position_.rotated(Vector3.UP, deg_to_rad(6.0))
	if id == "Lakan Bautista" and slot == "left_far":
		position_ = position_.rotated(Vector3.UP, LAKAN_LEFT_FAR_TURN)
	return position_


static func pose(id: String, slot: String) -> Transform3D:
	var data: Dictionary = MODELS[id]
	var position_: Vector3 = position_for(id, slot)
	var yaw: float = data.yaw
	if id not in ["Jack", "Carmen"]:
		# The supplied meshes have different local forward axes. Point the torso
		# into the table so the shoulder line follows its local tangent.
		yaw = atan2(position_.z, -position_.x) if id in ["Lakan Bautista", "Kage"] else atan2(position_.x, position_.z)
		if id == "Li Yunlong":
			# Rotate the calibrated pose around the table, including its small yaw offset.
			yaw += data.yaw - atan2(data.origin.x, data.origin.z)
	return Transform3D(Basis(Vector3.UP, yaw).scaled(Vector3.ONE * data.scale), position_ + Vector3(0, data.height, 0))
