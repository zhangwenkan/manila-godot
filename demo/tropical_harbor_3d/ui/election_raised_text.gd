extends Node3D

# Letter geometry is authored in Blender. Runtime only places shared imported meshes.
const GLYPHS = preload("res://demo/tropical_harbor_3d/assets/auction/notice_glyphs.glb")
const LETTER_SPACING := .085
static var glyph_meshes: Dictionary = {}

var text := "":
    set(value):
        if text != value:
            text=value
            _refresh()
var font_size := 44:
    set(value):
        if font_size != value:
            font_size=value
            _refresh()
var pixel_size := .0042:
    set(value):
        if pixel_size != value:
            pixel_size=value
            _refresh()
var max_width := 2.05:
    set(value):
        if max_width != value:
            max_width=value
            _refresh()
var color := Color("f4e4bc"):
    set(value):
        color=value
        _material.albedo_color=value
var missing_characters := ""
var rendered_bounds := AABB()
var _material := StandardMaterial3D.new()


func _init() -> void:
    _material.albedo_color=color
    _material.roughness=.57
    _material.metallic_specular=.27
    if glyph_meshes.is_empty():
        var library: Node=GLYPHS.instantiate()
        for glyph in library.find_children("g*","MeshInstance3D",true,false):
            glyph_meshes[String(glyph.name)]=glyph.mesh
        library.free()


func _refresh() -> void:
    for child in get_children():
        remove_child(child)
        child.queue_free()
    missing_characters=""
    rendered_bounds=AABB()
    if text.is_empty() or glyph_meshes.is_empty():
        return
    var letters: Array[Dictionary]=[]
    var width:=0.0
    for character in text:
        if character==" ":
            width+=.34
            continue
        var key:="g%04X"%character.unicode_at(0)
        if not glyph_meshes.has(key):
            missing_characters+=character
            key="g003F"
        var mesh: Mesh=glyph_meshes[key]
        letters.append({"mesh":mesh,"offset":width})
        width+=mesh.get_aabb().size.x+LETTER_SPACING
    width=maxf(0,width-LETTER_SPACING)
    var unit:=minf(font_size*pixel_size,max_width/maxf(width,.001))
    var first:=true
    for letter in letters:
        var instance:=MeshInstance3D.new()
        instance.mesh=letter.mesh
        instance.material_override=_material
        instance.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_ON
        instance.position.x=(float(letter.offset)-width*.5)*unit
        instance.scale=Vector3.ONE*unit
        add_child(instance)
        var bounds: AABB=instance.transform*instance.mesh.get_aabb()
        rendered_bounds=bounds if first else rendered_bounds.merge(bounds)
        first=false


func get_aabb() -> AABB:
    return rendered_bounds
