"""The demo feed preserves real data; explicit refresh rewrites eligible demo data only."""
import importlib.util
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from bson import ObjectId

from app.db import mongo, postgres
from app.db.models import Car, User
from app.db.repositories import PositionRepo

spec = importlib.util.spec_from_file_location(
    "demo_data_safety", Path(__file__).resolve().parents[2] / "scripts" / "demo_data.py")
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)

NOW = datetime(2026, 11, 23, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def feed_db(sql_db, mongo_db, monkeypatch):
    monkeypatch.setattr(mongo, "get_db", lambda: mongo_db)
    with postgres.session_scope() as session:
        session.add(User(id=1, name="Test owner", email="test@example.invalid", role="owner",
                         password_hash="not-a-login"))
        session.flush()
        session.add_all([
            Car(id=10, owner_id=1, plate=demo.CARS[0]["plate"], make=demo.CARS[0]["make"],
                model=demo.CARS[0]["model"], last_lat=0, last_lon=0),
            Car(id=11, owner_id=1, plate="REAL123", make="Toyota", model="Camry"),
            # Even a seed plate is insufficient when its car identity has changed.
            Car(id=12, owner_id=1, plate=demo.CARS[1]["plate"], make="Other", model="Vehicle"),
        ])
    return mongo_db


def position(car_id, timestamp=NOW, *, source=None):
    result = {"car_id": car_id, "ts": timestamp, "lat": 37.25, "lon": -121.8,
              "speed_kmh": 20, "heading": 90}
    if source is not None:
        result["source"] = source
    return result


def test_requires_explicit_opt_in_before_accessing_any_database(monkeypatch):
    def forbidden():
        pytest.fail("Missing opt-in must not access a database")

    monkeypatch.setattr(demo, "load_cars", forbidden)
    with pytest.raises(SystemExit) as exc:
        demo.main([])
    assert exc.value.code == 2


@pytest.mark.parametrize("args", [["--minutes", "0"], ["--minutes", "1441"], ["--offline", "-1"]])
def test_invalid_scope_and_duration_stop_before_database_access(monkeypatch, args):
    monkeypatch.setattr(demo, "load_cars", lambda: pytest.fail("Invalid arguments accessed a database"))
    with pytest.raises(SystemExit) as exc:
        demo.main(["--demo-only", *args])
    assert exc.value.code == 2


def test_scope_uses_seed_identity_instead_of_assuming_database_ids(feed_db):
    assert demo.load_cars() == [(10, 0, 0)]


def test_main_preserves_alerts_and_unrelated_positions_across_restarts(feed_db):
    feed_db.car_positions.insert_one(position(11))
    feed_db.alerts.insert_many([
        {"record_id": "seed-record", "car_id": 10, "timestamp": NOW - timedelta(days=30),
         "lat": 1, "lon": 2, "status": "resolved"},
        {"record_id": "real-record", "car_id": 11, "timestamp": NOW,
         "lat": 3, "lon": 4, "status": "new"},
    ])
    old_alerts = deepcopy(list(feed_db.alerts.find()))
    unrelated = deepcopy(list(feed_db.car_positions.find()))

    demo.main(["--demo-only", "--minutes", "1"])
    after_first = deepcopy(list(feed_db.car_positions.find()))
    assert len(after_first) == 13  # 12 new demo points, one unchanged real point.
    assert list(feed_db.car_positions.find({"car_id": 11})) == unrelated
    assert feed_db.car_positions.count_documents({"car_id": 12}) == 0
    assert feed_db.car_positions.count_documents({"car_id": 10, "source": demo.SOURCE}) == 12

    demo.main(["--demo-only", "--minutes", "2", "--keep-alerts"])
    assert list(feed_db.car_positions.find()) == after_first
    assert list(feed_db.alerts.find()) == old_alerts


@pytest.mark.parametrize("source", [None, "carla", "other-feed"])
def test_existing_real_or_legacy_history_is_untouched_even_when_offline(feed_db, source):
    repo = PositionRepo()
    repo.add(position(10, NOW - timedelta(days=30), source=source))
    # A newer marked demo point must not conceal an older real/untagged position.
    repo.add(position(10, NOW, source=demo.SOURCE))
    before = deepcopy(list(feed_db.car_positions.find()))
    assert demo.initialize_routes(repo, demo.load_cars(), NOW, 1, {10}) == {}
    assert list(feed_db.car_positions.find()) == before


def test_live_feed_hands_over_to_real_telemetry_without_changing_history(feed_db):
    repo = PositionRepo()
    state = demo.initialize_routes(repo, demo.load_cars(), NOW, 1, set())
    initial = deepcopy(list(feed_db.car_positions.find()))
    demo.tick_routes(repo, state, NOW + timedelta(seconds=5), set(), {10})
    assert feed_db.car_positions.count_documents({}) == 13
    assert list(feed_db.car_positions.find({"ts": {"$lte": NOW}})) == initial

    repo.add(position(10, NOW + timedelta(seconds=6), source="carla"))
    before_handover = deepcopy(list(feed_db.car_positions.find()))
    demo.tick_routes(repo, state, NOW + timedelta(seconds=10), set(), {10})
    assert state == {}
    assert list(feed_db.car_positions.find()) == before_handover
    assert demo.initialize_routes(repo, demo.load_cars(), NOW + timedelta(days=1), 120, set()) == {}
    assert list(feed_db.car_positions.find()) == before_handover


def test_real_telemetry_arriving_during_initial_history_stops_backfill(feed_db, monkeypatch):
    repo = PositionRepo()
    original_add = repo.add
    actual = position(10, NOW + timedelta(seconds=1), source="real-edge")
    inserted = False

    def edge_arrives_after_first_demo_point(point):
        nonlocal inserted
        result = original_add(point)
        if not inserted:
            inserted = True
            original_add(actual)
        return result

    monkeypatch.setattr(repo, "add", edge_arrives_after_first_demo_point)
    assert demo.initialize_routes(repo, demo.load_cars(), NOW, 1, set()) == {}
    assert feed_db.car_positions.count_documents({}) == 2
    stored = feed_db.car_positions.find_one({"source": "real-edge"})
    assert {key: value for key, value in stored.items() if key != "_id"} == actual


def test_offline_car_keeps_its_original_timestamps_on_restart(feed_db):
    repo = PositionRepo()
    state = demo.initialize_routes(repo, demo.load_cars(), NOW, 1, {10})
    before = deepcopy(list(feed_db.car_positions.find()))
    assert repo.latest(10)["ts"] == NOW - timedelta(minutes=10)
    demo.tick_routes(repo, state, NOW + timedelta(seconds=5), {10}, {10})
    restarted = demo.initialize_routes(repo, demo.load_cars(), NOW + timedelta(days=1), 120, {10})
    demo.tick_routes(repo, restarted, NOW + timedelta(days=1, seconds=5), {10}, {10})
    assert list(feed_db.car_positions.find()) == before


def test_quick_restart_or_duplicate_tick_never_replaces_a_demo_slot(feed_db):
    repo = PositionRepo()
    state = demo.initialize_routes(repo, demo.load_cars(), NOW, 1, set())
    demo.tick_routes(repo, state, NOW + timedelta(seconds=5, microseconds=1), set(), {10})
    before = deepcopy(list(feed_db.car_positions.find()))
    restarted = demo.initialize_routes(repo, demo.load_cars(), NOW + timedelta(seconds=6), 120, set())
    demo.tick_routes(repo, restarted, NOW + timedelta(seconds=9), set(), {10})
    assert list(feed_db.car_positions.find()) == before


def test_feed_stops_when_car_no_longer_matches_seed_identity(feed_db):
    repo = PositionRepo()
    state = demo.initialize_routes(repo, demo.load_cars(), NOW, 1, set())
    before = deepcopy(list(feed_db.car_positions.find()))
    with postgres.session_scope() as session:
        session.get(Car, 10).model = "A real replacement"
    demo.tick_routes(repo, state, NOW + timedelta(seconds=5), set(), {c[0] for c in demo.load_cars()})
    assert state == {}
    assert list(feed_db.car_positions.find()) == before


# --refresh remains explicit in every environment, with a second production acknowledgement.

@pytest.mark.parametrize("ack", [None, "", "true", "I_UNDERSTAND_DEMO_DATA_REWRITE ",
                                  "i_understand_demo_data_rewrite"])
@pytest.mark.parametrize("extra", [[], ["--keep-alerts"]])
def test_refresh_is_refused_in_production_before_database_access(monkeypatch, ack, extra):
    monkeypatch.setattr(demo, "get_settings", lambda: type("S", (), {"APP_ENV": "production"})())
    if ack is None:
        monkeypatch.delenv("DEMO_DATA_REFRESH_ACK", raising=False)
    else:
        monkeypatch.setenv("DEMO_DATA_REFRESH_ACK", ack)
    monkeypatch.setattr(demo, "load_cars", lambda: pytest.fail("Refused --refresh accessed a database"))
    monkeypatch.setattr(mongo, "ensure_indexes", lambda: pytest.fail("Refused --refresh accessed MongoDB"))
    with pytest.raises(SystemExit) as exc:
        demo.main(["--demo-only", "--refresh", *extra])
    assert exc.value.code == 2


def test_production_ack_does_not_bypass_demo_opt_in_or_enable_abbreviations(monkeypatch):
    monkeypatch.setenv("DEMO_DATA_REFRESH_ACK", demo.REFRESH_ACK)
    monkeypatch.setattr(demo, "load_cars", lambda: pytest.fail("Invalid refresh opt-in accessed a database"))
    for args in (["--refresh"], ["--demo-only", "--ref"]):
        with pytest.raises(SystemExit) as exc:
            demo.main(args)
        assert exc.value.code == 2


def historical_alert(car_id=10):
    original = demo.load_seed_alerts()[0]
    return {"_id": ObjectId(original["id"]), "record_id": original["record_id"], "car_id": car_id,
            "device_id": 91, "timestamp": NOW - timedelta(days=30), "lat": 1, "lon": 2,
            "status": "resolved", "sound_type": original["sound_type"], "confidence": original["confidence"],
            "s3_object_key": original["s3_object_key"],
            "import_provenance": {"source": "historical-alerts-v1", "audio_sha256": "unchanged-original"}}


def test_exact_production_ack_refreshes_imported_seed_ids_only_and_preserves_f13(feed_db, monkeypatch):
    monkeypatch.setattr(demo, "get_settings", lambda: type("S", (), {"APP_ENV": "production"})())
    monkeypatch.setenv("DEMO_DATA_REFRESH_ACK", "I_UNDERSTAND_DEMO_DATA_REWRITE")
    PositionRepo().add(position(10, NOW - timedelta(days=1), source=demo.SOURCE))
    original = historical_alert()
    feed_db.alerts.insert_one(deepcopy(original))
    record = {"record_id": original["record_id"], "car_id": 10, "captured_at": original["timestamp"],
              "received_timestamp": original["timestamp"], "alert_id": str(original["_id"]), "status": "processed"}
    feed_db.device_data_records.insert_one(deepcopy(record))
    before_records = deepcopy(list(feed_db.device_data_records.find()))
    before = datetime.now(timezone.utc)

    demo.main(["--demo-only", "--refresh", "--minutes", "1"])

    updated = feed_db.alerts.find_one({"_id": original["_id"]})
    assert updated["timestamp"] >= before - timedelta(minutes=1, seconds=5)
    assert (updated["lat"], updated["lon"]) != (1, 2)
    assert {key: value for key, value in updated.items() if key not in {"timestamp", "lat", "lon"}} == {
        key: value for key, value in original.items() if key not in {"timestamp", "lat", "lon"}}
    assert feed_db.car_positions.count_documents({"car_id": 10, "source": demo.SOURCE}) == 12
    assert list(feed_db.device_data_records.find()) == before_records


def test_production_refresh_retimes_all_25_including_edge_car_and_preserves_import_audit(
        sql_db, mongo_db, monkeypatch, capsys):
    from app.db.import_history import _documents

    monkeypatch.setattr(mongo, "get_db", lambda: mongo_db)
    monkeypatch.setattr(demo, "get_settings", lambda: type("S", (), {"APP_ENV": "production"})())
    monkeypatch.setenv("DEMO_DATA_REFRESH_ACK", demo.REFRESH_ACK)
    with postgres.session_scope() as session:
        session.add(User(id=90, name="Demo fixture owner", email="demo@example.invalid",
                         role="owner", password_hash="not-a-login"))
        session.flush()
        for car_id, car in enumerate(demo.CARS, 1):
            session.add(Car(id=car_id, owner_id=90, plate=car["plate"], make=car["make"], model=car["model"]))
    mapping = {car_id: (car_id, 100 + car_id) for car_id in range(1, 5)}
    for index, source in enumerate(demo.load_seed_alerts(), 1):
        alert, record = _documents(source, {"sha256": f"{index:064x}", "bytes": 200, "duration_s": .01}, mapping)
        mongo_db.alerts.insert_one(alert)
        mongo_db.device_data_records.insert_one(record)
    before_seeded = {doc["record_id"]: deepcopy(doc) for doc in mongo_db.alerts.find()}
    before_records = deepcopy(list(mongo_db.device_data_records.find()))
    assert len(before_seeded) == 25 and any(doc["car_id"] == 1 for doc in before_seeded.values())
    started = datetime.now(timezone.utc)
    PositionRepo().add(position(1, started - timedelta(days=1), source=demo.SOURCE))
    PositionRepo().add(position(1, started, source="carla_replay"))
    real_alert = {"record_id": "new-replay-record", "car_id": 1, "timestamp": started,
                  "sound_type": "traffic", "status": "new", "lat": 3, "lon": 4}
    mongo_db.alerts.insert_one(real_alert)
    before_car_one = deepcopy(list(mongo_db.car_positions.find({"car_id": 1})))
    before_real_alert = deepcopy(mongo_db.alerts.find_one({"record_id": "new-replay-record"}))

    demo.main(["--demo-only", "--refresh", "--minutes", "1", "--offline", "1", "4"])

    assert "Moved 25 development-seed alerts" in capsys.readouterr().out
    ended = datetime.now(timezone.utc)
    for record_id, original in before_seeded.items():
        updated = mongo_db.alerts.find_one({"record_id": record_id})
        assert started - timedelta(minutes=1, seconds=1) <= updated["timestamp"] <= ended
        assert updated["timestamp"] != original["timestamp"]
        assert {k: v for k, v in updated.items() if k not in {"timestamp", "lat", "lon"}} == {
            k: v for k, v in original.items() if k not in {"timestamp", "lat", "lon"}}
    assert list(mongo_db.device_data_records.find()) == before_records
    assert list(mongo_db.car_positions.find({"car_id": 1})) == before_car_one
    assert mongo_db.alerts.find_one({"record_id": "new-replay-record"}) == before_real_alert
    assert mongo_db.alerts.count_documents({}) == 26
    for car_id in (2, 3, 4):
        assert mongo_db.car_positions.count_documents({"car_id": car_id, "source": demo.SOURCE}) == 12


def test_refresh_rewrites_demo_history_to_end_now(feed_db):
    repo = PositionRepo()
    stale = position(10, NOW - timedelta(days=1), source=demo.SOURCE)
    repo.add(stale)
    started = datetime.now(timezone.utc)

    demo.main(["--demo-only", "--refresh", "--minutes", "1", "--keep-alerts"])

    points = list(feed_db.car_positions.find({"car_id": 10}))
    assert len(points) == 12 and all(p["source"] == demo.SOURCE for p in points)
    assert min(p["ts"] for p in points) > NOW            # the day-old point is gone
    assert max(p["ts"] for p in points) >= started - timedelta(seconds=demo.STEP_SECONDS)


@pytest.mark.parametrize("source", [None, "carla"])
def test_refresh_leaves_cars_with_non_demo_positions_untouched(feed_db, source):
    PositionRepo().add(position(10, NOW - timedelta(days=1), source=source))
    before = deepcopy(list(feed_db.car_positions.find()))
    demo.main(["--demo-only", "--refresh", "--minutes", "1", "--keep-alerts"])
    assert list(feed_db.car_positions.find()) == before


def test_refresh_moves_only_development_seed_alerts_into_the_window(feed_db):
    seed_record = demo.load_seed_alerts()[0]["record_id"]
    old = NOW - timedelta(days=30)
    feed_db.alerts.insert_many([
        {"record_id": seed_record, "car_id": 10, "timestamp": old, "lat": 1, "lon": 2, "status": "new"},
        {"record_id": "real-record", "car_id": 11, "timestamp": old, "lat": 3, "lon": 4, "status": "new"},
    ])
    started = datetime.now(timezone.utc)

    demo.main(["--demo-only", "--refresh", "--minutes", "1"])

    seeded = feed_db.alerts.find_one({"record_id": seed_record})
    assert seeded["timestamp"] >= started - timedelta(minutes=1, seconds=5)
    assert (seeded["lat"], seeded["lon"]) != (1, 2)       # placed on car 10's fresh route
    real = feed_db.alerts.find_one({"record_id": "real-record"})
    assert (real["timestamp"], real["lat"], real["lon"]) == (old, 3, 4)


@pytest.mark.parametrize("source", [None, "carla", "carla_replay"])
def test_refresh_retimes_seed_alerts_but_preserves_routes_when_car_has_real_positions(feed_db, source):
    repo = PositionRepo()
    repo.add(position(10, NOW - timedelta(days=1), source=demo.SOURCE))
    repo.add(position(10, NOW, source=source))
    feed_db.alerts.insert_one(historical_alert())
    before_positions = deepcopy(list(feed_db.car_positions.find()))
    before_alert = deepcopy(feed_db.alerts.find_one())
    started = datetime.now(timezone.utc)
    demo.main(["--demo-only", "--refresh", "--minutes", "1"])
    assert list(feed_db.car_positions.find()) == before_positions
    updated = feed_db.alerts.find_one()
    assert updated["timestamp"] >= started - timedelta(minutes=1, seconds=1)
    assert {k: v for k, v in updated.items() if k not in {"timestamp", "lat", "lon"}} == {
        k: v for k, v in before_alert.items() if k not in {"timestamp", "lat", "lon"}}


@pytest.mark.parametrize("has_route", [False, True])
@pytest.mark.parametrize("record_id", ["real-record", "replay-record", None])
def test_refresh_preserves_non_seed_alerts_and_routes_while_retiming_seed(feed_db, has_route, record_id):
    if has_route:
        PositionRepo().add(position(10, NOW - timedelta(days=1), source=demo.SOURCE))
    feed_db.alerts.insert_many([historical_alert(),
                               {"record_id": record_id, "car_id": 10, "timestamp": NOW,
                                "trigger": "traffic", "status": "new", "lat": 3, "lon": 4}])
    before_positions = deepcopy(list(feed_db.car_positions.find()))
    before_alerts = deepcopy(list(feed_db.alerts.find()))
    started = datetime.now(timezone.utc)
    demo.main(["--demo-only", "--refresh", "--minutes", "1"])
    assert list(feed_db.car_positions.find()) == before_positions
    assert feed_db.alerts.find_one({"_id": before_alerts[1]["_id"]}) == before_alerts[1]
    updated = feed_db.alerts.find_one({"_id": before_alerts[0]["_id"]})
    assert updated["timestamp"] >= started - timedelta(minutes=1, seconds=1)
    assert {k: v for k, v in updated.items() if k not in {"timestamp", "lat", "lon"}} == {
        k: v for k, v in before_alerts[0].items() if k not in {"timestamp", "lat", "lon"}}


def test_retime_never_reaches_seed_record_on_car_outside_natural_key_scope(feed_db):
    feed_db.alerts.insert_one(historical_alert(car_id=12))
    PositionRepo().add(position(12, NOW - timedelta(days=1), source=demo.SOURCE))
    old_alerts = deepcopy(list(feed_db.alerts.find()))
    old_positions = deepcopy(list(feed_db.car_positions.find({"car_id": 12})))
    demo.main(["--demo-only", "--refresh", "--minutes", "1"])
    assert list(feed_db.alerts.find()) == old_alerts
    assert list(feed_db.car_positions.find({"car_id": 12})) == old_positions


def test_retime_reads_real_telemetry_without_mutating_it(feed_db, monkeypatch):
    feed_db.alerts.insert_one(historical_alert())
    PositionRepo().add(position(10, source=demo.SOURCE))
    before = deepcopy(feed_db.alerts.find_one())
    track = PositionRepo.track
    def real_position_arrives(repo, *args):
        repo.add(position(10, source="carla_replay"))
        return track(repo, *args)
    monkeypatch.setattr(PositionRepo, "track", real_position_arrives)
    assert demo.retime_seeded_alerts(1, NOW, {10}) == 1
    updated = feed_db.alerts.find_one()
    assert updated["timestamp"] == NOW - timedelta(minutes=1)
    assert {k: v for k, v in updated.items() if k not in {"timestamp", "lat", "lon"}} == {
        k: v for k, v in before.items() if k not in {"timestamp", "lat", "lon"}}
    assert feed_db.car_positions.count_documents({"car_id": 10}) == 2
    actual = feed_db.car_positions.find_one({"source": "carla_replay"})
    assert {k: v for k, v in actual.items() if k != "_id"} == position(10, source="carla_replay")


def test_live_refresh_hands_over_to_new_real_alerts(feed_db):
    repo = PositionRepo()
    state = demo.initialize_routes(repo, demo.load_cars(), NOW, 1, set(), protect_alerts=True)
    before = deepcopy(list(feed_db.car_positions.find()))
    feed_db.alerts.insert_one({"car_id": 10, "record_id": "new-real-record", "timestamp": NOW})
    demo.tick_routes(repo, state, NOW + timedelta(seconds=5), set(), {10}, protect_alerts=True)
    assert state == {}
    assert list(feed_db.car_positions.find()) == before
