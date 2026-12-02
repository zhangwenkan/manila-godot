extends "res://character_preview/cinematic/character_select.gd"

# The board reads these existing card resources for player portraits and turn order.
const Card = preload("res://card/character_card.gd")
var cards: Array[Card] = []
var confirmed_index := -1


func _ready() -> void:
	$Cards.hide()
	for card in $Cards.get_children():
		if card is Card:
			cards.append(card)
	character_confirmed.connect(_remember_card)
	super()


func open(character_id: String = "") -> void:
	if character_id.is_empty() and confirmed_index >= 0 and confirmed_index < cards.size():
		character_id = cards[confirmed_index].character_name_en
	super(character_id)


func _remember_card(character_id: String, _display_name: String) -> void:
	for i in cards.size():
		if cards[i].character_name_en == character_id:
			confirmed_index = i
			break
