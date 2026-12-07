extends SceneTree
const Fleet = preload("res://demo/tropical_harbor_3d/fleet/fleet_state.gd")
const Auction = preload("res://demo/tropical_harbor_3d/fleet/harbor_auction.gd")
var checks := 0
var failed := 0

func verify(ok: bool, why: String) -> void:
    checks += 1
    if not ok:
        failed += 1
        push_error(why)

func _initialize() -> void:
    for count in [3, 4]:
        var fleet := Fleet.new(count)
        var g := Auction.new(fleet)
        var funds := 30
        var round_order := fleet.clockwise_seats()
        var expected := [0,2,1] if count == 3 else [0,3,2,1]
        verify(round_order == expected,"clockwise around the current table seats")
        var challenger: int = round_order[1]
        verify(not g.bid(0, 0) and not g.bid(0, funds+1) and not g.bid(1, 2), "invalid bids")
        for i in round_order:
            verify(g.turn == i and g.fold(i), "clockwise first pass")
        verify(g.turn == 0 and not g.passed.has(true), "uncontested first election reopens")
        verify(g.bid(0, 3) and g.bid(challenger, 7) and not g.bid(round_order[2], 7), "public strictly increasing bids")
        for i in range(2,count):
            verify(g.fold(round_order[i]), "rotate")
        verify(g.bid(0, 9) and g.bids[0] == [3,9], "return to outbid player")
        verify(g.fold(challenger) and not g.fold(challenger), "resolve once")
        verify(fleet.harbormaster == 0 and fleet.players[0].cash == 21 and fleet.players[1].cash == 30, "only winner charged")
        verify(not g.take_seal(1) and g.take_seal(0), "seal belongs to winner")
        var stock: int = fleet.stock_supply.jade
        verify(g.choose_stock(0, "jade") and not g.choose_stock(0, "jade"), "buy once")
        verify(fleet.stock_supply.jade == stock-1 and fleet.players[0].cash == 16, "stock payment")
        g.starts = [1,1,1]
        verify(not g.sail(0) and fleet.voyage == 0, "invalid starts atomic")
        g.starts = [5,4,0]
        verify(g.sail(0) and not g.sail(0) and fleet.voyage == 1, "launch once")
        fleet.harbormaster = count-1
        g = Auction.new(fleet)
        for i in count:
            verify(g.turn == round_order[(round_order.find(count-1)+i)%count] and g.fold(g.turn), "incumbent starts next auction")
        verify(g.leader == count-1 and g.price == 0 and fleet.players[count-1].cash == funds, "incumbent retained for free")
        verify(g.take_seal(g.leader), "AI takes seal")
        g.ai_prepare()
        verify(g.sail(count-1) and fleet.current_player == count-1, "AI chooses load and dispatches first")
    print("AUCTION_RULES checks=%d failed=%d" % [checks,failed])
    quit(int(failed != 0))
