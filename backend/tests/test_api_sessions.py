"""Siklus hidup sesi dan riwayat: /api/sessions."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from .conftest import Register
from .helpers import START, FakeClock, assert_error, start_session


def _end(client: TestClient, auth: dict[str, str], sid: str) -> Any:
    return client.post(f"/api/sessions/{sid}/end", headers=auth)


class TestStart:
    def test_pomodoro(self, client: TestClient, auth: dict[str, str]) -> None:
        s = start_session(client, auth)
        assert len(s["id"]) == 16
        assert s == {
            "id": s["id"],
            "method": "pomodoro",
            "preset": "25/5",
            "cycles": 4,
            "buzzer": True,
            "location": "Kamar",
            "status": "running",
            "startedAt": int(START.timestamp() * 1000),
            "pausedAt": None,
            "pausedTotal": 0,
            "elapsedS": 0.0,
            "deviceSessionId": None,
        }

    def test_fokus_bebas_drops_preset_and_cycles(self, client: TestClient, auth: dict[str, str]) -> None:
        s = start_session(client, auth, method="bebas", preset="50/10", cycles=6, buzzer=False, location="Perpustakaan")
        assert (s["preset"], s["cycles"], s["buzzer"], s["location"]) == (None, None, False, "Perpustakaan")

    @pytest.mark.parametrize(
        ("body", "needle"),
        [
            ({"method": "pomodoro"}, "Pomodoro butuh preset"),
            ({"method": "pomodoro", "preset": "25/5"}, "Pomodoro butuh preset"),
            ({"method": "pomodoro", "cycles": 4}, "Pomodoro butuh preset"),
            ({"method": "santai"}, "pomodoro"),
            ({}, "Wajib"),
            ({"method": "pomodoro", "preset": "30/5", "cycles": 4}, "25/5"),
            ({"method": "pomodoro", "preset": "25/5", "cycles": 0}, "Minimal 1"),
            ({"method": "pomodoro", "preset": "25/5", "cycles": 13}, "Maksimal 12"),
            ({"method": "pomodoro", "preset": "25/5", "cycles": "4"}, "bilangan bulat"),
            ({"method": "bebas", "buzzer": "ya"}, "true atau false"),
            ({"method": "bebas", "location": ""}, "minimal 1"),
            ({"method": "bebas", "location": "x" * 41}, "maksimal 40"),
            ({"method": "bebas", "location": "Kamar\nTidur"}, "kontrol"),
            ({"method": "bebas", "startedAt": 1}, "tidak dikenal"),
        ],
    )
    def test_invalid(self, client: TestClient, auth: dict[str, str], body: dict[str, Any], needle: str) -> None:
        r = assert_error(client.post("/api/sessions", json=body, headers=auth), 422, "validation_error")
        assert any(needle in e["message"] for e in r["errors"]), r
        assert_error(client.get("/api/sessions/active", headers=auth), 404, "no_active_session")

    def test_only_one_open_session(self, client: TestClient, auth: dict[str, str]) -> None:
        s = start_session(client, auth)
        assert_error(client.post("/api/sessions", json={"method": "bebas"}, headers=auth), 409, "session_open")
        client.post(f"/api/sessions/{s['id']}/pause", headers=auth)
        assert_error(client.post("/api/sessions", json={"method": "bebas"}, headers=auth), 409, "session_open")

    def test_other_users_can_start_their_own(self, client: TestClient, register: Register) -> None:
        start_session(client, register("a@contoh.com"))
        start_session(client, register("b@contoh.com"))

    def test_requires_login(self, client: TestClient) -> None:
        assert_error(client.post("/api/sessions", json={"method": "bebas"}), 401, "not_authenticated")


class TestLifecycle:
    def test_active_and_pause_resume_timing(self, client: TestClient, auth: dict[str, str], clock: FakeClock) -> None:
        assert_error(client.get("/api/sessions/active", headers=auth), 404, "no_active_session")
        sid = start_session(client, auth)["id"]
        clock.advance(120)
        assert client.get("/api/sessions/active", headers=auth).json()["elapsedS"] == 120.0

        paused = client.post(f"/api/sessions/{sid}/pause", headers=auth).json()
        assert paused["status"] == "paused" and paused["pausedAt"] == int(clock.now.timestamp() * 1000)
        clock.advance(300)  # waktu jeda tidak dihitung
        assert client.get("/api/sessions/active", headers=auth).json()["elapsedS"] == 120.0

        resumed = client.post(f"/api/sessions/{sid}/resume", headers=auth).json()
        assert resumed["status"] == "running" and resumed["pausedTotal"] == 300_000 and resumed["pausedAt"] is None
        clock.advance(60)
        assert client.get("/api/sessions/active", headers=auth).json()["elapsedS"] == 180.0

    def test_invalid_transitions(self, client: TestClient, auth: dict[str, str]) -> None:
        sid = start_session(client, auth)["id"]
        assert_error(client.post(f"/api/sessions/{sid}/resume", headers=auth), 409, "session_running")
        client.post(f"/api/sessions/{sid}/pause", headers=auth)
        assert_error(client.post(f"/api/sessions/{sid}/pause", headers=auth), 409, "session_paused")
        assert _end(client, auth, sid).status_code == 200
        for action in ("pause", "resume", "end"):
            assert_error(client.post(f"/api/sessions/{sid}/{action}", headers=auth), 409, "session_completed")

    def test_end_while_paused_excludes_pause(self, client: TestClient, auth: dict[str, str], clock: FakeClock) -> None:
        sid = start_session(client, auth)["id"]
        clock.advance(25 * 60)
        client.post(f"/api/sessions/{sid}/pause", headers=auth)
        clock.advance(3600)
        out = _end(client, auth, sid).json()
        assert out["minutes"] == 25 and out["cycles"] == 1

    def test_end_without_device_data(self, client: TestClient, auth: dict[str, str], clock: FakeClock) -> None:
        sid = start_session(client, auth)["id"]
        clock.advance(31 * 60)
        out = _end(client, auth, sid).json()
        assert out["dataSource"] == "none" and out["level"] is None and out["score"] is None
        assert out["minutes"] == 31 and out["cycles"] == 2 and out["cyclesTarget"] == 4
        assert out["start"] == "09:00" and out["end"] == "09:31"  # WIB
        assert out["date"] == "2026-12-11T02:00:00Z"
        assert "Alat tidak mengirim data" in out["report"]
        assert [e[1] for e in out["events"]] == ["Sesi Pomodoro dimulai", "Sesi selesai · ringkasan tersimpan"]
        assert_error(client.get("/api/sessions/active", headers=auth), 404, "no_active_session")

    def test_events_record_pause_and_resume(self, client: TestClient, auth: dict[str, str], clock: FakeClock) -> None:
        sid = start_session(client, auth, method="bebas")["id"]
        clock.advance(600)
        client.post(f"/api/sessions/{sid}/pause", headers=auth)
        clock.advance(60)
        client.post(f"/api/sessions/{sid}/resume", headers=auth)
        clock.advance(60)
        events = _end(client, auth, sid).json()["events"]
        assert events == [
            ["09:00", "Sesi Fokus Bebas dimulai", "INFO"],
            ["09:10", "Sesi dijeda", "INFO"],
            ["09:11", "Sesi dilanjutkan", "INFO"],
            ["09:12", "Sesi selesai · ringkasan tersimpan", "INFO"],
        ]


class TestAccess:
    def test_other_users_session_is_404(self, client: TestClient, register: Register) -> None:
        a = register("a@contoh.com")
        b = register("b@contoh.com")
        sid = start_session(client, a)["id"]
        for method, path in [
            ("post", f"/api/sessions/{sid}/pause"),
            ("post", f"/api/sessions/{sid}/end"),
            ("get", f"/api/sessions/{sid}"),
            ("delete", f"/api/sessions/{sid}"),
        ]:
            assert_error(getattr(client, method)(path, headers=b), 404, "session_not_found")
        assert client.get("/api/sessions/active", headers=a).status_code == 200

    @pytest.mark.parametrize("sid", ["abc", "ZZZZZZZZZZZZZZZZ", "0123456789abcdef0", "../../etc/passwd"])
    def test_malformed_id(self, client: TestClient, auth: dict[str, str], sid: str) -> None:
        r = client.post(f"/api/sessions/{sid}/pause", headers=auth)
        assert r.status_code in (404, 422)
        assert r.json()["code"] in ("validation_error", "not_found")

    def test_unknown_id(self, client: TestClient, auth: dict[str, str]) -> None:
        assert_error(client.get("/api/sessions/0123456789abcdef", headers=auth), 404, "session_not_found")

    def test_detail_of_running_session(self, client: TestClient, auth: dict[str, str]) -> None:
        sid = start_session(client, auth)["id"]
        assert_error(client.get(f"/api/sessions/{sid}", headers=auth), 409, "session_not_finished")


class TestHistory:
    def _make(self, client: TestClient, auth: dict[str, str], clock: FakeClock, method: str, minutes: int) -> str:
        body = {"method": method, "preset": "25/5", "cycles": 4}
        sid = client.post("/api/sessions", json=body, headers=auth).json()["id"]
        clock.advance(minutes * 60)
        _end(client, auth, sid)
        clock.advance(3600)
        return sid

    def test_list_filter_and_pagination(self, client: TestClient, auth: dict[str, str], clock: FakeClock) -> None:
        ids = [self._make(client, auth, clock, m, 10 + i) for i, m in enumerate(["pomodoro", "bebas", "pomodoro"])]
        start_session(client, auth)  # sesi berjalan tidak masuk riwayat

        r = client.get("/api/sessions", headers=auth).json()
        assert r["total"] == 3 and [s["id"] for s in r["items"]] == ids[::-1]  # terbaru dulu
        assert r["limit"] == 20 and r["offset"] == 0

        r = client.get("/api/sessions?method=pomodoro", headers=auth).json()
        assert r["total"] == 2 and {s["method"] for s in r["items"]} == {"pomodoro"}

        r = client.get("/api/sessions?limit=1&offset=1", headers=auth).json()
        assert r["total"] == 3 and [s["id"] for s in r["items"]] == [ids[1]]

        r = client.get("/api/sessions?offset=10", headers=auth).json()
        assert r["total"] == 3 and r["items"] == []

    def test_date_range_uses_local_days(self, client: TestClient, auth: dict[str, str], clock: FakeClock) -> None:
        clock.now = clock.now.replace(hour=16, minute=30)  # 23:30 WIB, 11 Des
        first = self._make(client, auth, clock, "bebas", 10)
        clock.now = clock.now.replace(day=11, hour=17, minute=30)  # 00:30 WIB, 12 Des
        second = self._make(client, auth, clock, "bebas", 10)
        day11 = client.get("/api/sessions?from=2026-12-11&to=2026-12-11", headers=auth).json()
        day12 = client.get("/api/sessions?from=2026-12-12", headers=auth).json()
        assert [s["id"] for s in day11["items"]] == [first]
        assert [s["id"] for s in day12["items"]] == [second]

    @pytest.mark.parametrize(
        "query",
        ["method=santai", "limit=0", "limit=101", "offset=-1", "from=11-12-2026", "from=2026-02-30", "limit=abc"],
    )
    def test_bad_query(self, client: TestClient, auth: dict[str, str], query: str) -> None:
        assert_error(client.get(f"/api/sessions?{query}", headers=auth), 422, "validation_error")

    def test_from_after_to(self, client: TestClient, auth: dict[str, str]) -> None:
        r = assert_error(
            client.get("/api/sessions?from=2026-12-12&to=2026-12-11", headers=auth), 422, "validation_error"
        )
        assert "from" in r["detail"]

    def test_history_is_private(self, client: TestClient, register: Register, clock: FakeClock) -> None:
        a = register("a@contoh.com")
        b = register("b@contoh.com")
        self._make(client, a, clock, "bebas", 5)
        assert client.get("/api/sessions", headers=b).json()["total"] == 0


class TestDelete:
    def test_cancel_running_then_start_again(self, client: TestClient, auth: dict[str, str]) -> None:
        sid = start_session(client, auth)["id"]
        r = client.delete(f"/api/sessions/{sid}", headers=auth)
        assert r.status_code == 204 and r.content == b""
        assert_error(client.get("/api/sessions/active", headers=auth), 404, "no_active_session")
        start_session(client, auth)

    def test_delete_completed(self, client: TestClient, auth: dict[str, str]) -> None:
        sid = start_session(client, auth)["id"]
        _end(client, auth, sid)
        assert client.delete(f"/api/sessions/{sid}", headers=auth).status_code == 204
        assert_error(client.get(f"/api/sessions/{sid}", headers=auth), 404, "session_not_found")
        assert_error(client.delete(f"/api/sessions/{sid}", headers=auth), 404, "session_not_found")
        assert client.get("/api/sessions", headers=auth).json()["total"] == 0
