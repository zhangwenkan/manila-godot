extends SceneTree

const STATE = preload("res://demo/tropical_harbor_3d/fleet/fleet_state.gd")
var checks := 0
var failures := 0


func check(condition: bool, message: String) -> void:
    checks += 1
    if not condition:
        failures += 1
        push_error("FLEET_STATE_FAIL: " + message)


func _initialize() -> void:
    check_share_market()
    for requested in [5, 6, 99]:
        check(STATE.new(requested).players.size() == 4, "requested counts above four are capped")
    check(STATE.new(2).players.size() == 3, "new game minimum remains three")
    check_seating()
    check(STATE.new().players.size() == 4, "harbor starts with four players")
    for count in [3, 4]:
        var game := STATE.new(count)
        game.start_voyage(["jade", "silk", "ginseng"], [3, 3, 3])
        var slots := [[0, 0], [1, 0], [2, 0], [0, 1], [1, 1]]
        var crew := 4 if count == 3 else 3
        for seat in count:
            var player := game.players[seat]
            check(game.current_player == seat and player.character_id == STATE.CHARACTER_IDS[seat],
                "turn order follows assigned seats")
            check(player.cash == 30 and player.available == crew, "opening purse and crew")
            check(game.place(slots[seat][0], slots[seat][1], seat).is_empty(), "seat can dispatch")
        check(game.current_player == 0, "turn returns to first seat")
        game.assign_character(0, "Kage")
        game.assign_character(1, "Kage")
        check(game.players[0].character_id == "Carmen" and game.players[1].character_id == "Kage",
            "choosing an occupied character keeps both seats distinct")
        game.start_voyage(["silk", "ginseng", "nutmeg"], [3, 3, 3])
        check(game.players[0].character_id == "Carmen" and game.players[0].available == crew
            and game.players[0].cash == 27, "new voyage keeps seat identity and money")
    var state := STATE.new(3)
    var ids: Array = STATE.CARGO.keys()
    for a in ids:
        for b in ids:
            for c in ids:
                var cargos := [a, b, c]
                var distinct: bool = a != b and b != c and a != c
                var error := state.start_voyage(cargos, [0, 4, 5])
                check(error.is_empty() == distinct, "four choose three uniqueness")
                if distinct:
                    for i in 3:
                        check(state.ships[i].cargo_id == cargos[i], "cargo order")
                        check(state.ships[i].slots.size() == STATE.CARGO[cargos[i]].costs.size(), "cargo capacity")
    for a in 6:
        for b in 6:
            for c in 6:
                var error := state.start_voyage(["jade", "silk", "ginseng"], [a, b, c])
                check(error.is_empty() == (a + b + c == 9), "start sum")
    state.start_voyage(["jade", "silk", "ginseng"], [0, 4, 5])
    var before := JSON.stringify(state.ships)
    check(not state.start_voyage(["jade", "silk", "ginseng"], [-1, 5, 5]).is_empty(), "negative start")
    check(not state.start_voyage(["jade", "silk", "ginseng"], [1.0, 3, 5]).is_empty(), "integer start")
    check(JSON.stringify(state.ships) == before, "invalid setup is atomic")
    check(not state.place(0, 1, 0).is_empty(), "cheapest first")
    check(state.place(0, 0, 0).is_empty(), "player zero may occupy")
    check(state.ships[0].slots[0].owner == 0, "zero is not vacancy")
    check(state.players[0].cash == 27 and state.players[0].available == 3, "single charge")
    var balance: int = state.players[0].cash
    check(not state.place(0, 0, 0).is_empty() and state.players[0].cash == balance, "double-click cannot double-charge")
    check(state.place(0, 1, 1).is_empty(), "second cheapest")
    check(state.placement_error(0, 2, 2).is_empty() and state.placement_error(0, 3, 2).is_empty(), "equal cost seats both legal")
    check(state.place(0, 3, 2).is_empty(), "choose later equal seat")
    check(state.place(0, 2, 0).is_empty(), "same player may occupy twice")
    check(not state.place(0, 4, 1).is_empty(), "out of range seat")
    state.start_voyage(["silk", "ginseng", "nutmeg"], [0, 4, 5])
    check(state.ships[0].slots.size() == 3 and state.ships[0].slots[0].owner == -1, "fourth seat and owners cleared")
    check(state.players[0].cash == 22 and state.players[0].available == 4, "new voyage preserves money and returns crew")
    check(not state.roll([0, 4, 5]).is_empty() and state.rolls == 0, "invalid dice atomic")
    check(state.roll([1, 6, 6]).is_empty(), "first independent dice")
    check(state.ships[0].progress == 1 and state.ships[1].progress == 10 and state.ships[2].progress == 11, "independent movement")
    state.roll([1, 3, 3])
    check(state.ships[1].progress == 13 and not state.ships[1].arrived, "13 not harbor")
    check(state.ships[2].arrived and state.ships[2].berth == 0, "first arrival gets berth zero regardless of lane")
    check(not state.placement_error(2, 0, state.current_player).is_empty(), "arrived rejects crew")
    state.roll([1, 6, 6])
    check(state.ships[2].progress == 14 and state.ships[2].berth == 0, "arrived ship unchanged")
    check(state.ships[1].progress == 14 and state.ships[1].berth == 1, "overshoot discarded, next berth")
    check(state.ships[0].progress == 3, "reachable extreme gap")
    check(not state.roll([1, 1, 1]).is_empty(), "no fourth roll")
    check(not state.place(0, 0, state.current_player).is_empty(), "no dispatch after third roll")
    state.start_voyage(["jade", "silk", "ginseng"], [3, 3, 3])
    state.players[0].cash = 0
    check(not state.place(0, 0, 0).is_empty(), "insufficient funds is explicit")
    state.players[0].cash = 30
    state.players[0].available = 0
    check(not state.place(0, 0, 0).is_empty(), "no crew")
    print("FLEET_STATE_%s checks=%d failures=%d" % ["PASS" if failures == 0 else "FAIL", checks, failures])
    quit(0 if failures == 0 else 2)


func check_share_market() -> void:
    for count in [3, 4]:
        var table := STATE.new(count)
        var certificates: Dictionary = table.stock_supply.duplicate()
        for player in table.players:
            var hand_size := 0
            for cargo_id in player.holdings:
                var copies: int = player.holdings[cargo_id]
                hand_size += copies
                certificates[cargo_id] += copies
            check(hand_size == 2 and table.stock_value(player.player_id) == 0, "two opening shares at market zero")
        for cargo_id in STATE.CARGO:
            check(certificates[cargo_id] == 5, "dealing conserves each cargo's five certificates")
            check(table.stock_supply[cargo_id] >= 2, "two copies per cargo reserved from the opening deal")
    var game := STATE.new()
    var cargos := ["jade", "silk", "ginseng"]
    var starts := [3, 3, 3]
    var hands := game.players.duplicate(true)
    for expected_price in [5, 10, 20, 30]:
        check(game.start_voyage(cargos, starts).is_empty(), "a new voyage preserves the market")
        game.roll([6, 1, 6])
        game.roll([6, 1, 6])
        check(not game.settle_market(), "early arrivals do not revalue shares mid-voyage")
        game.roll([1, 1, 1])
        check(game.settle_market() and not game.settle_market(), "only one revaluation at voyage end")
        check(game.market_prices.jade == expected_price and game.market_prices.ginseng == expected_price,
                "successful cargo rises one printed step")
        check(game.market_prices.silk == 0 and game.market_prices.nutmeg == 0,
                "missed port and omitted cargo keep their price")
        for player in game.players:
            var held: Dictionary = hands[player.player_id].holdings
            check(held == player.holdings and game.stock_value(player.player_id) ==
                    (int(held.jade) + int(held.ginseng)) * expected_price,
                    "personal total values only the owner's shares and hands persist")
        check(game.market_closed == (expected_price == 30), "first price of 30 ends the game")
    check(not game.start_voyage(cargos, starts).is_empty() and game.voyage == 4, "no fifth voyage after market closes")
    var early := STATE.new()
    early.start_voyage(cargos, starts)
    early.roll([6, 6, 6])
    early.roll([6, 6, 6])
    check(early.next_berth == 3 and not early.roll([1, 1, 1]).is_empty(), "all in port ends even before third throw")
    early.start_voyage(cargos, starts)
    check(early.voyage == 2 and early.market_prices.jade == 5 and not early.settle_market(),
            "starting next voyage settles the completed market if necessary")


func check_seating() -> void:
    # Local palm-bottom points measured from the fitted Li Yunlong GLB.
    var li_palms := [Vector3(-.102534687, -.009634048, -.209298685),
        Vector3(.121420509, -.009634048, -.189327355)]
    for slot in ["left_far", "left_near", "right_far", "right_near"]:
        var pose: Transform3D = STATE.SEATING.pose("Li Yunlong", slot)
        for palm in li_palms:
            var contact: Vector3 = pose * palm
            check(contact.y >= 1.105 and contact.y < 1.110,
                "Li palm rests at tabletop height in " + slot)
            check(Vector2(contact.x, contact.z).length() < 1.44,
                "Li palm remains inside the supporting tabletop in " + slot)
    # Every legal four-character roster, including ones without either fixed character.
    for a in 6:
        for b in range(a + 1, 6):
            for c in range(b + 1, 6):
                for d in range(c + 1, 6):
                    var game := STATE.new(4)
                    var ids := [a, b, c, d]
                    for actor in 4:
                        game.players[actor].character_id = STATE.CHARACTER_IDS[ids[actor]]
                    var seats: Dictionary = STATE.SEATING.assign(game.players)
                    check(seats.size() == 4, "every four-character roster gets four seats")
                    var used: Array = []
                    var left_count := 0
                    var right_count := 0
                    for id in seats:
                        check(seats[id] not in used, "each participant has a unique seat")
                        used.append(seats[id])
                        if STATE.SEATING.position_for(id, seats[id]).x < 0:
                            left_count += 1
                        else:
                            right_count += 1
                        if id == "Jack":
                            check(seats[id] == "jack", "Jack retains his fixed seat")
                        elif id == "Carmen":
                            check(seats[id] == "right", "Carmen retains her fixed seat")
                        else:
                            check(seats[id] != "jack", "substitutes stay out of back-facing foreground")
                    check(left_count == 2 and right_count == 2, "four participants flank the ballot box two per side")
                    var order := game.clockwise_seats()
                    check(order.size() == 4, "clockwise order includes every participant once")
                    var last_rank := -1
                    for actor in order:
                        var rank: int = STATE.SEATING.CLOCKWISE.find(seats[game.players[actor].character_id])
                        check(rank > last_rank, "rules follow actual physical clockwise seats")
                        last_rank = rank
                    game.players.reverse()
                    check(STATE.SEATING.assign(game.players) == seats, "seat assignment does not depend on player-array order")
