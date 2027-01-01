"""Exercise a temporary HA instance on loopback with synthetic device states."""

import asyncio, tempfile, shutil, sys, logging
from pathlib import Path
from homeassistant import core, bootstrap, loader
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from homeassistant.components import frontend
from aiohttp import ClientSession

logging.basicConfig(level=logging.WARNING)


async def main():
    with tempfile.TemporaryDirectory() as d:
        shutil.copytree(
            Path(__file__).resolve().parents[1] / "custom_components",
            d + "/custom_components",
        )
        sys.path.insert(0, d)
        h = core.HomeAssistant(d)
        loader.async_setup(h)
        h.config.skip_pip = True
        # Exclude unrelated hardware, analytics and discovery in the loopback fixture.
        bootstrap.DEFAULT_INTEGRATIONS = {
            "frontend",
            "network",
            "sensor",
            "button",
            "remote",
            "media_player",
            "brands",
            "logger",
        }
        import ifaddr

        ifaddr.get_adapters = lambda: []
        await bootstrap.async_from_config_dict(
            {
                "homeassistant": {
                    "name": "Test",
                    "latitude": 40,
                    "longitude": -90,
                    "time_zone": "America/Chicago",
                    "elevation": 1,
                    "unit_system": "us_customary",
                },
                "frontend": {},
                "http": {"server_host": "127.0.0.1", "server_port": 18124},
            },
            h,
        )
        await h.async_start()
        try:
            assert "frontend" in h.config.components

            async def flow():
                return await h.config_entries.flow.async_init(
                    "eddie_tv", context={"source": "user"}
                )

            def entity(domain, provider, name, value):
                rec = er.async_get(h).async_get_or_create(
                    domain, provider, name, suggested_object_id=name
                )
                h.states.async_set(rec.entity_id, value)
                return rec.entity_id

            remote = entity(
                "remote",
                "androidtv_remote",
                "test_room_remote",
                "unavailable",
            )
            wake = entity(
                "button",
                "esphome",
                "test_node_wake_xiaomi_ble",
                "unknown",
            )
            adb = entity("media_player", "androidtv", "test_room_box", "unavailable")
            mqtt = entity("sensor", "mqtt", "eddie_tv_xiaomi_uptime", "unavailable")
            f = await flow()
            assert f["type"] == "form", f
            import probatio
            from homeassistant.helpers import config_validation as cv

            ui = probatio.to_field_list(
                f["data_schema"], custom_serializer=cv.custom_serializer
            )
            assert [x["name"] for x in ui if x.get("required")] == [
                "room",
                "remote",
                "auto_launch",
            ]
            fields = {
                str(k): k.description.get("suggested_value")
                for k in f["data_schema"].schema
                if k.description
            }
            assert fields == dict(remote=remote, wake_button=wake, mqtt_uptime=mqtt), (
                fields
            )
            values = dict(
                room="Media Room",
                auto_launch=True,
                adb_entity=adb,
                native_adb=False,
                **fields,
            )

            async def submit(f, v):
                return await h.config_entries.flow.async_configure(f["flow_id"], v)

            bad = await submit(
                f,
                {
                    **values,
                    "adb_entity": entity("media_player", "cast", "wrong", "idle"),
                },
            )
            assert bad["errors"]["adb_entity"] == "wrong_entity"
            ok = await submit(bad, values)
            assert ok["type"] == "create_entry", ok
            e = ok["result"]
            await h.async_block_till_done()
            from custom_components.eddie_tv import URL, sensor

            assert URL in h.data[frontend.DATA_EXTRA_MODULE_URL].urls, e.state
            async with ClientSession() as session:
                async with session.get("http://127.0.0.1:18124" + URL) as resp:
                    assert (
                        resp.status == 200 and "eddie-tv-room" in await resp.text()
                    ), resp.status
            rid = er.async_get(h).async_get_entity_id(
                "sensor", "eddie_tv", e.entry_id + "_room"
            )

            def room():
                return h.states.get(rid)

            def attr(k):
                return room().attributes[k]

            print("Room loaded:", rid, flush=True)
            assert rid == "sensor.eddie_tv_media_room_connection"
            assert room().attributes["bindings"]["remote"] == remote
            assert e.state.value == "loaded"
            from homeassistant.helpers import translation

            texts = await translation.async_get_translations(
                h, "en", "config", {"eddie_tv"}
            )
            assert any(x == "Android TV Remote" for x in texts.values()), texts
            assert (
                room().state == "remote_offline" and attr("adb_provider") == "androidtv"
            )
            assert (await submit(await flow(), values))["errors"][
                "remote"
            ] == "duplicate"
            other = dict(
                room="Bedroom",
                remote=entity("remote", "androidtv_remote", "bed", "off"),
                auto_launch=False,
                native_adb=False,
            )
            second = (await submit(await flow(), other))["result"]
            await h.async_block_till_done()

            async def state(ent, v):
                h.states.async_set(ent, v)
                await asyncio.sleep(0.02)

            async def press():
                await state(wake, dt_util.utcnow().isoformat())

            assert sensor.SETTLE == 2 and sensor.WINDOW == 90
            sensor.SETTLE = 0.09
            sensor.WINDOW = 0.42
            await state(remote, "off")
            await state(wake, "unavailable")
            assert room().state == "standby"
            await state(remote, "unavailable")
            assert room().state == "wake_offline"
            await state(wake, "unknown")
            await state(wake, "2020-01-01T01:02:00+00:00")
            assert not attr("pending_presses")
            await press()
            assert room().state == "waking"
            await press()
            await state(remote, "on")
            await state(remote, "off")
            await asyncio.sleep(0.13)
            assert attr("pending_presses") == 2 and not attr("recent_wakes")
            await state(remote, "on")
            await asyncio.sleep(0.13)
            assert (
                room().state == "connected" and attr("recent_wakes")[0]["requests"] == 2
            )
            await press()
            assert not attr("pending_presses")
            await state(remote, "off")
            await press()
            await asyncio.sleep(0.53)
            assert attr("recent_wakes")[0]["result"] == "unconfirmed"
            for _ in range(11):
                await press()
                await state(remote, "on")
                await asyncio.sleep(0.14)
                await state(remote, "off")
            assert (
                len(attr("recent_wakes")) == 10
                and attr("recent_wakes")[0]["requests"] == 1
            )
            opts = await h.config_entries.options.async_init(e.entry_id)
            alt = entity("media_player", "adb_mdns", "alt", "idle")
            save = await h.config_entries.options.async_configure(
                opts["flow_id"], {**fields, "adb_entity": alt, "auto_launch": False}
            )
            assert save["type"] == "create_entry", save
            await h.async_block_till_done()
            assert (
                attr("adb_provider") == "adb_mdns"
                and not attr("bindings")["auto_launch"]
            )
            assert len(attr("recent_wakes")) == 10
            await press()
            room2 = er.async_get(h).async_get_entity_id(
                "sensor", "eddie_tv", second.entry_id + "_room"
            )
            assert (
                h.states.get(room2).attributes["recent_wakes"] == []
                and h.states.get(room2).state == "standby"
            )
            from custom_components.eddie_tv import controller, link
            from unittest.mock import patch
            from types import SimpleNamespace
            from homeassistant.exceptions import HomeAssistantError

            subscribed = {}

            async def ready(hass):
                return True

            async def subscribe(hass, topic, cb, qos):
                subscribed[topic] = cb
                return lambda: subscribed.pop(topic, None)

            actions = []

            def execute(path, last, fallback, action, expires, verify=False):
                actions.append(action)
                if action == "bluetooth":
                    return (
                        41234,
                        "10:00:00:00:00:11\n Bonded devices:\n   C0:00:00:00:00:01 [ LE ] Xiaomi RC\n   C0:00:00:00:00:02 [ LE ] Xiaomi RC\n",
                    )
                return 41234, "Restart requested" if action == "restart" else "Verified"

            from homeassistant.helpers import device_registry as dr
            from custom_components.eddie_tv import discovery

            device = dr.async_get(h).async_get_or_create(
                config_entry_id=e.entry_id, identifiers={("esphome", "fixture")}
            )
            registry = er.async_get(h)
            registry.async_update_entity(wake, device_id=device.id)
            devices = dr.async_get(h)
            tv = devices.async_get_or_create(
                config_entry_id=e.entry_id,
                identifiers={("androidtv_remote", "test_tv")},
                name="Theater TV",
            )
            registry.async_update_entity(remote, device_id=tv.id)
            await h.async_block_till_done()
            assert attr("room") == "Theater TV", attr("room")
            assert registry.async_get(wake).name == "Wake Theater TV"
            devices.async_update_device(tv.id, name_by_user="Media Room Projector")
            await h.async_block_till_done()
            assert attr("room") == "Media Room Projector", attr("room")
            assert registry.async_get(wake).name == "Wake Media Room Projector"
            registry.async_update_entity(wake, name="My custom button")
            room_device = registry.async_get(rid).device_id
            devices.async_update_device(room_device, name_by_user="Movie Room")
            await h.async_block_till_done()
            assert attr("room") == "Movie Room"
            assert registry.async_get(wake).name == "My custom button"
            registry.async_update_entity(wake, name=None)
            await h.async_block_till_done()
            assert registry.async_get(wake).name == "Wake Movie Room"
            assert attr("bindings")["wake_button"] == wake
            print(
                "Room and wake names, custom override and stable IDs passed", flush=True
            )
            target = registry.async_get_or_create(
                "text",
                "esphome",
                "target",
                suggested_object_id="test_eddie_wake_target",
                device_id=device.id,
                original_name="Eddie wake target",
            ).entity_id
            for n in (2, 3):
                btn = registry.async_get_or_create(
                    "button",
                    "esphome",
                    f"wake{n}",
                    device_id=device.id,
                    original_name=f"Wake device {n}",
                ).entity_id
                assert discovery.target(h, btn) is None
                slot = registry.async_get_or_create(
                    "text",
                    "esphome",
                    f"target{n}",
                    device_id=device.id,
                    original_name=f"Eddie wake target {n}",
                ).entity_id
                assert discovery.target(h, btn) == slot
                assert discovery.target(h, wake) == target
            assert discovery.bluetooth(
                "10:00:00:00:00:11\nBonded devices:\n C0:00:00:00:00:23 [ LE ] Chromecast Remote\n"
            )[1] == ["C0:00:00:00:00:23"]
            h.states.async_set(target, "Unassigned")
            pair_service = discovery.SERVICE_TYPE_PAIRING
            connect_service = discovery.SERVICE_TYPE_TLS_CONNECT

            def service(addr, port, kind):
                return SimpleNamespace(host=addr, port=port, type=kind)

            box = "10.0.0.44"
            with patch.object(
                discovery,
                "discover_services",
                return_value=[
                    service(box, 39879, pair_service),
                    service(box, 41234, connect_service),
                    service("10.0.0.9", 5555, connect_service),
                    service("203.0.113.1", 34001, pair_service),
                    service("10.0.0.8", 41011, connect_service),
                    service("10.0.0.8", 41012, connect_service),
                ],
            ):
                assert discovery.discover() == {box: (39879, 41234)}
            for raw, reason in [
                ("null", "adapter"),
                (
                    "10:00:00:00:00:11\nBonded devices:\nC0:00:00:00:00:02 [ LE ] Headphones",
                    "no_remote",
                ),
            ]:
                try:
                    discovery.bluetooth(raw)
                    raise AssertionError("Should have refused the target")
                except link.Refused as exc:
                    assert str(exc) == reason
            written = []

            async def save_target(call):
                assert call.data["entity_id"] == target
                written.append(call.data["value"])
                h.states.async_set(target, discovery.ready_value(written[-1]))

            h.services.async_register("text", "set_value", save_target)

            real_operate = link.operate

            def fake_pair(path, port, pin, host):
                assert host == "10.0.0.44"
                assert port == 39879 and pin == "012345"
                path.parent.mkdir(exist_ok=True)
                path.write_text(
                    '{"key":"fixture","serial":"sample","host":"10.0.0.44","port":41234}'
                )

            with (
                patch.object(controller.mqtt, "async_wait_for_mqtt_client", ready),
                patch.object(controller.mqtt, "async_subscribe", subscribe),
                patch.object(link, "operate", execute),
                patch.object(link, "enroll", fake_pair),
                patch.object(
                    discovery, "discover", return_value={"10.0.0.44": (39879, 41234)}
                ),
            ):

                def configure(step, values):
                    return h.config_entries.options.async_configure(
                        step["flow_id"], values
                    )

                opts = await h.config_entries.options.async_init(e.entry_id)
                step = await configure(
                    opts,
                    dict(
                        remote=remote,
                        wake_button=wake,
                        auto_launch=True,
                        native_adb=True,
                    ),
                )
                assert step["step_id"] == "discover", step
                step = await configure(
                    step, {"box": "10.0.0.44", "configure_wake": True}
                )
                assert step["step_id"] == "pair", step
                probatio.to_field_list(
                    step["data_schema"], custom_serializer=cv.custom_serializer
                )
                bad = await configure(step, dict(connect_port=41234))
                assert bad["errors"]["base"] == "need_pair", bad
                bad = await configure(
                    step, dict(connect_port=41234, pairing_port=41234, code="012345")
                )
                assert "pairing_port" in bad["errors"], bad
                done = await configure(
                    step, dict(connect_port=41234, pairing_port=39879, code="012345")
                )
                assert done["step_id"] == "confirm", done
                assert not written
                h.states.async_set(target, "unavailable")
                done = await configure(done, {"remote": "1"})
                assert done["errors"]["base"] == "assign_failed", done
                assert not written
                h.states.async_set(target, "Unassigned")
                done = await configure(done, {"remote": "1"})
                assert written == ["10:00:00:00:00:11|C0:00:00:00:00:02"], written
                assert done["type"] == "create_entry", done
                await h.async_block_till_done()
                await asyncio.sleep(0.05)
                assert (
                    "012345" not in str(e.options) and "pairing_port" not in e.options
                )
                assert attr("adb_provider") == "eddie_tv" and "adb_entity" not in attr(
                    "bindings"
                )
                assert len(subscribed) == 3, subscribed
                assert actions == ["bluetooth"], actions
                await state(remote, "on")
                data = dict(entity_id=rid)
                result = await h.services.async_call(
                    "eddie_tv", "check", data, blocking=True, return_response=True
                )
                assert result["port"] == 41234 and attr("direct")["status"] == "online"
                assert attr("direct")["mqtt"] == "Subscribed"
                topic = "eddie_tv/media_room/apps_request"
                for payload, retain in [
                    ("other", False),
                    ("CHECK_APP_APPROVAL", True),
                    ("CHECK_APP_APPROVAL", False),
                ]:
                    subscribed[topic](
                        SimpleNamespace(topic=topic, retain=retain, payload=payload)
                    )
                await asyncio.sleep(0.1)
                assert actions == ["bluetooth", "check", "apps"], actions
                topic = "eddie_tv/media_room/shortcut_request"
                for payload, retain in [
                    ("CHECK_APP_APPROVAL", False),
                    ("CHECK_SHORTCUT_APPROVAL", True),
                    ("CHECK_SHORTCUT_APPROVAL", False),
                ]:
                    subscribed[topic](
                        SimpleNamespace(topic=topic, retain=retain, payload=payload)
                    )
                await asyncio.sleep(0.1)
                assert actions.count("ensure_accessibility") == 1
                await h.services.async_call(
                    "eddie_tv",
                    "ensure_accessibility",
                    data,
                    blocking=True,
                    return_response=True,
                )
                assert actions.count("ensure_accessibility") == 2
                from homeassistant.helpers import service

                desc = await h.async_add_executor_job(
                    service._load_services_file,
                    await loader.async_get_integration(h, "eddie_tv"),
                )
                assert "shortcut_access" in desc and "install_agent" in desc
                a = controller.room_topics("eddie_aaaaaaaaaaaa_uptime", True)
                b = controller.room_topics("eddie_bbbbbbbbbbbb_uptime", False)
                assert len(a) == 6 and len(b) == 3 and not (a.keys() & b.keys())
                assert not controller.room_topics("invalid", False)
                assert "eddie_tv/bbbbbbbbbbbb/apps_request" in b
                from homeassistant.components import persistent_notification as pn
                from datetime import timedelta

                unit = h.data["eddie_tv_units"][e.entry_id]
                t = dt_util.utcnow()
                with (
                    patch.object(pn, "async_create") as notify,
                    patch.object(pn, "async_dismiss") as dismiss,
                ):
                    unit.failures = 3
                    unit.sensor.monitor(t)
                    unit.sensor.monitor(t + timedelta(seconds=89))
                    notify.assert_not_called()
                    unit.sensor.monitor(t + timedelta(seconds=90))
                    unit.sensor.monitor(t + timedelta(seconds=120))
                    notify.assert_called_once()
                    unit.failures = 0
                    unit.sensor.monitor(t + timedelta(seconds=150))
                    dismiss.assert_called_once()
                print("Isolated MQTT topics and delayed ADB alert and recovery passed")

                async def review(ctx=None, **choices):
                    return await h.services.async_call(
                        "eddie_tv",
                        "shortcut_access",
                        dict(data, **choices),
                        blocking=True,
                        return_response=True,
                        context=ctx,
                    )

                await review()
                assert actions[-1] == "shortcut_inspect"
                admin = await h.auth.async_create_user(
                    "test owner", group_ids=["system-admin"]
                )
                ctx = core.Context(user_id=admin.id)
                assert "launcher" in desc
                for mode in ("preview", "apply", "restore"):
                    try:
                        await h.services.async_call(
                            "eddie_tv",
                            "launcher",
                            dict(data, mode=mode),
                            blocking=True,
                            context=ctx,
                        )
                    except HomeAssistantError:
                        pass
                    else:
                        raise AssertionError("unconfirmed launcher change accepted")
                for actor, confirmed in [
                    (None, True),
                    (ctx, False),
                    (core.Context(user_id=admin.id, parent_id="another"), True),
                ]:
                    try:
                        await review(actor, mode="allow", confirm=confirmed)
                    except HomeAssistantError:
                        pass
                    else:
                        raise AssertionError("Missing direct confirmation accepted")
                assert actions[-1] == "shortcut_inspect"
                for actor, ok in [
                    (None, True),
                    (ctx, False),
                    (core.Context(user_id=admin.id, parent_id="test"), True),
                    (ctx, True),
                ]:
                    try:
                        await h.services.async_call(
                            "eddie_tv",
                            "install_agent",
                            dict(data, confirm=ok),
                            blocking=True,
                            context=actor,
                        )
                    except HomeAssistantError:
                        assert actor is not ctx or not ok
                    else:
                        assert actor is ctx and ok
                assert actions.count("install_agent") == 1
                import time
                from unittest.mock import AsyncMock

                with patch.object(unit, "execute", new_callable=AsyncMock) as send:
                    unit.busy = True
                    await unit.request("ensure_accessibility", time.monotonic() + 0.025)
                    send.assert_not_awaited()
                    until = time.monotonic() + 2
                    pending = asyncio.create_task(
                        unit.request("ensure_accessibility", until)
                    )
                    await asyncio.sleep(0.02)
                    send.assert_not_awaited()
                    await unit.request("ensure_accessibility", until)
                    unit.busy = False
                    await pending
                    send.assert_awaited_once_with("ensure_accessibility", until)
                print(
                    "Grant waits for active installer, expires on time and ignores duplicates"
                )
                for mode in ("remember", "forget"):
                    for actor, confirmed in [
                        (None, True),
                        (ctx, False),
                        (core.Context(user_id=admin.id, parent_id="other"), True),
                    ]:
                        try:
                            await review(actor, mode=mode, confirm=confirmed)
                        except HomeAssistantError:
                            pass
                        else:
                            raise AssertionError("unconfirmed shortcut preference")
                await review(ctx, mode="remember", confirm=True)
                assert actions[-1] == "shortcut_remember"
                stopped = await review(ctx, mode="forget", confirm=True)
                assert (
                    "off" in stopped["result"]
                    and not attr("direct")["shortcut_updates"]
                )
                await review(ctx, mode="allow", confirm=True)
                await review(ctx, mode="restore", confirm=True)
                assert actions[-2:] == ["shortcut_allow", "shortcut_restore"]
                print("Manual shortcut review and explicit admin confirmation passed")
                for confirm in (False, True):
                    try:
                        await h.services.async_call(
                            "eddie_tv",
                            "restart",
                            dict(data, confirm=confirm),
                            blocking=True,
                        )
                        assert confirm
                    except HomeAssistantError:
                        assert not confirm
                assert actions.count("restart") == 1
                await state(remote, "off")
                assert attr("direct")["status"] == "standby"
                await state(remote, "on")
                await asyncio.sleep(4.4)
                assert (
                    actions[-1] == "check" and attr("direct")["status"] == "online"
                ), actions
                # Reconfigure after an ESP upgrade with no new PIN or mDNS record.
                # A failed probe must keep both the live key and the target intact.
                live = controller.keyfile(h, e)
                original = await h.async_add_executor_job(live.read_bytes)
                attempts = []

                def offline(port, key, host):
                    attempts.append(port)
                    raise TimeoutError

                def online(port, key, host):
                    attempts.append(port)
                    if port != 41234:
                        raise TimeoutError
                    assert host == box and key == b"fixture"

                    def shell(command, **kwargs):
                        if command == link.IDENTIFY:
                            return "MiTV-AFMU0\ntwilight\n0\nsample"
                        assert "bluetooth_manager" in command
                        return "10:00:00:00:00:11\nBonded devices:\nC0:00:00:00:00:02 [ LE ] Xiaomi RC"

                    return SimpleNamespace(shell=shell, close=lambda: None)

                with (
                    patch.object(link, "operate", real_operate),
                    patch.object(
                        link, "enroll", side_effect=AssertionError("unexpected pairing")
                    ),
                    patch.object(discovery, "discover", return_value={}),
                    patch.object(link, "discover_connect_services", return_value=[]),
                ):

                    async def saved_room():
                        options = await h.config_entries.options.async_init(e.entry_id)
                        select = await configure(
                            options,
                            dict(
                                remote=remote,
                                wake_button=wake,
                                auto_launch=True,
                                native_adb=True,
                            ),
                        )
                        return await configure(
                            select, dict(box=box, configure_wake=True)
                        )

                    with patch.object(link, "connect", offline):
                        retry = await saved_room()
                        assert retry["errors"] == {"base": "connect_failed"}, retry
                        assert attempts == [41234], attempts
                    with patch.object(link, "connect", online):
                        confirmed = await configure(retry, dict(connect_port=42000))
                        assert confirmed["step_id"] == "confirm", confirmed
                        assert attempts == [41234, 42000, 41234], attempts
                        assert (
                            await h.async_add_executor_job(live.read_bytes) == original
                        )
                        h.config_entries.options.async_abort(confirmed["flow_id"])
                        confirmed = await saved_room()
                        assert confirmed["step_id"] == "confirm", confirmed
                        assert attempts[-1] == 41234
                        assert len(written) == 1
                        saved = await configure(confirmed, {})
                        assert saved["type"] == "create_entry" and len(written) == 1, (
                            saved
                        )
                        await h.async_block_till_done()
                print(
                    "Saved room, offline retry, last port fallback and unchanged ESP target passed"
                )
                await h.config_entries.async_remove(e.entry_id)
                await h.async_block_till_done()
                assert not subscribed
                assert registry.async_get(wake).name is None
                assert not await h.async_add_executor_job(
                    controller.keyfile(h, e).exists
                )
                print(
                    "Direct options, PIN handling, MQTT, services, standby, wake, removal passed"
                )
                direct = await submit(
                    await flow(),
                    dict(
                        room="Office",
                        remote=remote,
                        wake_button=wake,
                        auto_launch=True,
                        native_adb=True,
                    ),
                )
                assert direct["step_id"] == "discover", direct
                direct = await submit(direct, dict(box="manual", configure_wake=False))
                direct = await submit(direct, dict(host="203.0.113.10"))
                assert direct["errors"]["host"] == "local_ip", direct
                direct = await submit(
                    direct,
                    dict(
                        host=box, connect_port=41234, pairing_port=39879, code="012345"
                    ),
                )
                assert direct["step_id"] == "confirm", direct
                direct = await submit(direct, {})
                assert direct["type"] == "create_entry", direct
                fresh = direct["result"]
                await h.async_block_till_done()
                assert fresh.options["adb_host"] == box and len(written) == 1
                assert await h.async_add_executor_job(
                    controller.keyfile(h, fresh).exists
                )
                await h.config_entries.async_remove(fresh.entry_id)
                print(
                    "Service filtering, manual fallback and direct first setup passed"
                )
            await h.async_block_till_done()
            assert URL in h.data[frontend.DATA_EXTRA_MODULE_URL].urls
            await h.config_entries.async_remove(second.entry_id)
            await h.async_block_till_done()
            await asyncio.sleep(0.5)
            assert URL not in h.data[frontend.DATA_EXTRA_MODULE_URL].urls and not room()
            print(
                "Room setup, validation, module delivery, event tracking, restore, options and removal passed"
            )
        finally:
            await h.async_stop(force=True)


asyncio.run(main())
