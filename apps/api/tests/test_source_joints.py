import numpy as np
from app.ink_layers import Strips
from app.plan_model import PlanModel
from app.source_joints import close_source_joints


def scene(monkeypatch, bridge=True, opening=False):
    points = [(10, 10), (90, 10), (90, 90), (10, 90), (50, 35), (50, 65)]
    m = PlanModel.model_validate({
        "id": "joints", "imageTransform": {"width": 400, "height": 400},
        "nodes": [{"id": str(i), "x": x, "y": y} for i, (x, y) in enumerate(points)],
        "walls": [{"id": str(i), "a": str(a), "b": str(b), "thicknessPx": 8}
                  for i, (a, b) in enumerate([(0, 1), (1, 2), (2, 3), (3, 0), (4, 5)])],
        "openings": ([{
            "id": "opening", "kind": "window", "status": "proposed",
            "span": [{"x": 50, "y": 20}, {"x": 50, "y": 30}],
        }] if opening else []),
    })
    empty = np.zeros((400, 400), bool)
    material = empty.copy()
    material[10 if bridge else 35:91 if bridge else 66, 47:54] = True
    strips = Strips(empty, empty, empty, empty, {}, structural_colour=material, boundary_mask=empty)
    monkeypatch.setattr("app.ink_layers.wall_strips", lambda _: strips)
    return m, np.zeros((400, 400, 3), np.uint8)


def test_source_joint_repairs_both_ends_and_is_idempotent(monkeypatch):
    model, image = scene(monkeypatch)
    fixed = close_source_joints(model, image)
    fixed = PlanModel.model_validate(fixed.dump())
    wall = next(w for w in fixed.walls if w.id == "4")
    nodes = {n.id: n for n in fixed.nodes}
    assert nodes[wall.a].y == 10 and nodes[wall.b].y == 90
    for end in (wall.a, wall.b):
        assert any(w.id != wall.id and end in (w.a, w.b) for w in fixed.walls)
    assert close_source_joints(fixed, image).dump() == fixed.dump()


def test_blank_gap_is_not_authorized_by_nearby_wall_pixels(monkeypatch):
    model, image = scene(monkeypatch, bridge=False)
    fixed = close_source_joints(model, image)
    assert fixed.nodes == model.nodes


def test_proposed_window_vetoes_a_source_backed_repair(monkeypatch):
    model, image = scene(monkeypatch, opening=True)
    fixed = close_source_joints(model, image)
    nodes = {n.id: n for n in fixed.nodes}
    assert nodes["4"].y == 35
    assert fixed.openings == model.openings


def test_manual_wall_is_not_extended(monkeypatch):
    model, image = scene(monkeypatch)
    model.walls[-1].source = "user"
    assert close_source_joints(model, image).nodes == model.nodes


def test_thin_dimension_stroke_cannot_authorize_extension(monkeypatch):
    model, image = scene(monkeypatch)
    empty = np.zeros(image.shape[:2], bool)
    material = empty.copy()
    material[10:91, 50] = True
    strips = Strips(empty, empty, empty, empty, {}, structural_colour=material, boundary_mask=empty)
    monkeypatch.setattr("app.ink_layers.wall_strips", lambda _: strips)
    assert close_source_joints(model, image).nodes == model.nodes


def test_hosted_opening_stays_in_place_when_host_start_extends(monkeypatch):
    model, image = scene(monkeypatch)
    data = model.dump()
    data["openings"] = [{"id": "window", "kind": "window", "hostWallId": "4",
                         "offsetPx": 10, "widthPx": 10, "status": "confirmed"}]
    model = PlanModel.model_validate(data)
    fixed = close_source_joints(model, image)
    opening = fixed.openings[0]
    assert opening.offset_px == 35
    assert opening.width_px == 10 and opening.status == "confirmed"
    wall = next(w for w in fixed.walls if w.id == "4")
    nodes = {n.id: n for n in fixed.nodes}
    start = nodes[wall.a].y + opening.offset_px
    assert (start, start + opening.width_px) == (45, 55)
    for key in (wall.a, wall.b):
        assert any(w.id != wall.id and key in (w.a, w.b) for w in fixed.walls)


def test_source_backed_collinear_seam_is_welded(monkeypatch):
    model, image = scene(monkeypatch)
    data = model.dump()
    data["walls"] = [{"id": "a", "a": "0", "b": "4", "thicknessPx": 8},
                     {"id": "b", "a": "5", "b": "1", "thicknessPx": 8}]
    data["nodes"] = [{"id": i, "x": x, "y": y}
                     for i, x, y in [("0", 10, 50), ("4", 40, 50), ("5", 60, 52), ("1", 90, 52)]]
    model = PlanModel.model_validate(data)
    empty = np.zeros(image.shape[:2], bool)
    material = empty.copy()
    material[47:54, 10:91] = True
    strips = Strips(empty, empty, empty, empty, {}, structural_colour=material, boundary_mask=empty)
    monkeypatch.setattr("app.ink_layers.wall_strips", lambda _: strips)
    fixed = close_source_joints(model, image)
    assert fixed.walls[0].b == fixed.walls[1].a
    assert len({n.y for n in fixed.nodes}) == 1
    assert close_source_joints(fixed, image).dump() == fixed.dump()


def test_small_jamb_seam_aligns_without_changing_opening_width():
    from app.wall_alignment import align_walls

    model = PlanModel.model_validate({
        "id": "jamb", "imageTransform": {"width": 400, "height": 400},
        "nodes": [{"id": i, "x": x, "y": y}
                  for i, x, y in [("a", 10, 50), ("b", 40, 50), ("c", 49, 50.7), ("d", 90, 50.7)]],
        "walls": [{"id": "a", "a": "a", "b": "b", "thicknessPx": 13.4},
                  {"id": "b", "a": "c", "b": "d", "thicknessPx": 13.4}],
        "openings": [{"id": "window", "kind": "window", "hostWallId": "b",
                      "offsetPx": 0, "widthPx": 41, "status": "confirmed"}],
    })
    fixed = align_walls(model)
    assert fixed.walls[0].b == fixed.walls[1].a
    assert fixed.openings[0].width_px == 41
    assert fixed.openings[0].span[0].x == 49
    assert fixed.openings[0].span[1].x == 90
    assert len({n.y for n in fixed.nodes}) == 1


def test_capped_return_recovers_an_omitted_wall_but_respects_a_window(monkeypatch):
    from app.capped_returns import detect_returns, restore_returns

    model, image = scene(monkeypatch)
    data = model.dump()
    data["walls"].pop()
    model = PlanModel.model_validate(data)
    image[:] = 220
    image[42:90, 47:53] = 180
    image[38:90, [46, 53]] = 60
    material = np.zeros(image.shape[:2], bool)
    material[42:90, 47:53] = True
    empty = np.zeros_like(material)
    strips = Strips(empty, empty, empty, empty, {}, structural_colour=material, boundary_mask=empty)
    assert not detect_returns(image, strips)
    image[38, 46:54] = 60  # actual wall cap rather than two uncapped strokes
    candidates = detect_returns(image, strips)
    fixed = PlanModel.model_validate(restore_returns(model, candidates).dump())
    added = next(w for w in fixed.walls if w.id.startswith("source-"))
    nodes = {n.id: n for n in fixed.nodes}
    assert (nodes[added.a].y, nodes[added.b].y) == (38, 90)
    assert sum(added.b in (w.a, w.b) for w in fixed.walls) == 3
    assert restore_returns(fixed, candidates).dump() == fixed.dump()
    data["openings"] = [{"id": "window", "kind": "window", "hostWallId": "2",
                         "offsetPx": 30, "widthPx": 20, "status": "confirmed"}]
    with_window = PlanModel.model_validate(data)
    assert restore_returns(with_window, candidates) == with_window


def test_bathroom_beside_stairs_closes_without_shifting_door(monkeypatch):
    model, image = scene(monkeypatch)
    data = model.dump()
    data["openings"] = [{"id": "entry", "kind": "door", "hostWallId": "0",
                         "offsetPx": 8, "widthPx": 18, "status": "confirmed"}]
    fixed = close_source_joints(PlanModel.model_validate(data), image)
    nodes = {n.id: n for n in fixed.nodes}
    divider = next(w for w in fixed.walls if w.id == "4")
    assert sorted(nodes[k].y for k in (divider.a, divider.b)) == [10, 90]
    door, = fixed.openings
    host = next(w for w in fixed.walls if w.id == door.host_wall_id)
    assert nodes[host.a].x + door.offset_px == 18
    assert door.width_px == 18


def test_yard_dimension_dash_and_car_mark_do_not_delete_manual_partition(monkeypatch):
    from app.detached_walls import prune_detached_photo_walls

    model, _ = scene(monkeypatch)
    data = model.dump()
    data["walls"][-1]["source"] = "user"
    for i, (x, y) in enumerate([(160, 150), (180, 150), (230, 200), (230, 220), (250, 200)]):
        data["nodes"].append(dict(id=f"n{i}", x=x, y=y))
    for i, (a, b) in enumerate([(0, 1), (2, 3), (2, 4)]):
        data["walls"].append(dict(id=f"mark{i}", a=f"n{a}", b=f"n{b}", thicknessPx=5))
    from types import SimpleNamespace

    draft = PlanModel.model_validate(data)
    assert prune_detached_photo_walls(draft, [])[1] == 0
    trace = SimpleNamespace(kind="wall", id="top", start=model.nodes[0], end=model.nodes[1],
                            thickness_px=8, boundary_supported=True)
    fixed, count = prune_detached_photo_walls(draft, [trace])
    assert count == 3
    assert {w.id for w in fixed.walls} == {w.id for w in model.walls}
    assert fixed.nodes == model.nodes
