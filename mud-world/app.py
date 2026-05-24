"""MUD 世界 HTTP 服务。接收网关转发的指令，返回文字描述；定时广播怪物 AI 事件与天气。"""
from __future__ import annotations

import os
import queue
import threading
import time

import requests
from flask import Flask, jsonify, request

from world import World

app = Flask(__name__)
world = World()

GATEWAY_URL = os.environ.get("GATEWAY_URL", "http://127.0.0.1:8080")

_broadcast_queue: queue.Queue = queue.Queue()
_broadcast_session = requests.Session()


def _broadcast_worker():
    while True:
        try:
            item = _broadcast_queue.get()
            if item is None:
                break
            lines, scope, room_id, player_id, sound = item
            payload = {
                "lines": lines,
                "scope": scope,
            }
            if room_id is not None:
                payload["room_id"] = room_id
            if player_id is not None:
                payload["player_id"] = player_id
            if sound is not None:
                payload["sound"] = sound
            try:
                _broadcast_session.post(
                    GATEWAY_URL + "/api/broadcast",
                    json=payload,
                    timeout=2,
                )
            except Exception:
                pass
        except Exception:
            pass


_broadcast_thread = threading.Thread(target=_broadcast_worker, daemon=True)
_broadcast_thread.start()


def broadcast(lines, scope="all", room_id=None, player_id=None, sound=None):
    """把事件推给网关（异步，不阻塞调用方）。"""
    _broadcast_queue.put((lines, scope, room_id, player_id, sound))


@app.post("/api/join")
def join():
    data = request.get_json(force=True) or {}
    name = (data.get("name") or "无名氏").strip()[:16] or "无名氏"
    p = world.add_player(name)
    results = [
        f"欢迎来到 X10 世界，{p.name}！",
        "你醒来时发现自己站在新手村广场上……",
        "输入 help 查看可用指令。",
    ] + world.describe_room(p.id)
    direct_lines, sound_tag = _extract_sound(results)
    broadcast([f"{p.name} 进入了世界。"], scope="all")
    resp = {"playerId": p.id, "lines": direct_lines}
    if sound_tag:
        resp["sound"] = sound_tag
    return jsonify(resp)


@app.post("/api/leave")
def leave():
    data = request.get_json(force=True) or {}
    pid = data.get("playerId")
    if pid:
        with world.lock:
            p = world.players.get(pid)
            name = p.name if p else "某人"
        world.remove_player(pid)
        broadcast([f"{name} 离开了世界。"], scope="all")
    return jsonify({"ok": True})


@app.post("/api/cmd")
def cmd():
    data = request.get_json(force=True) or {}
    pid = data.get("playerId")
    text = data.get("cmd", "")
    results = world.parse_cmd(pid, text)
    direct_lines, sound_tag = _extract_sound(results)
    for ln in results:
        if isinstance(ln, dict) and ln.get("__meta__"):
            _handle_meta(ln)
    resp = {"lines": direct_lines}
    if sound_tag:
        resp["sound"] = sound_tag
    return jsonify(resp)


def _extract_sound(results):
    """从结果中提取 SOUND meta，返回 (lines, sound_tag)。"""
    lines = []
    sound = None
    for ln in results:
        if isinstance(ln, dict) and ln.get("__meta__") and ln.get("kind") == "SOUND":
            sound = ln.get("sound")
        elif isinstance(ln, str):
            lines.append(ln)
    return lines, sound


def _handle_meta(meta: dict):
    kind = meta.get("kind", "")
    room_id = meta.get("room_id")
    text = meta.get("text", "")
    if kind == "SOUND":
        return
    if kind in ("SAY", "LEAVE", "ENTER", "KILL", "DEATH", "COMBAT") and room_id and text:
        broadcast([text], scope="room", room_id=room_id)


def ai_loop():
    while True:
        time.sleep(8)
        try:
            events = world.monster_ai_tick()
            for e in events:
                broadcast(
                    e["lines"],
                    scope=e.get("scope", "all"),
                    room_id=e.get("room_id"),
                    player_id=e.get("player_id"),
                )
        except Exception as ex:
            print("ai_loop error:", ex)


def weather_loop():
    while True:
        time.sleep(25)
        try:
            evt = world.weather_tick()
            if evt:
                broadcast(
                    evt["lines"],
                    scope=evt.get("scope", "all"),
                    sound=evt.get("sound"),
                )
        except Exception as ex:
            print("weather_loop error:", ex)


@app.get("/api/status")
def status():
    with world.lock:
        return jsonify({
            "players": len(world.players),
            "rooms": list(world.rooms.keys()),
            "weather": world.weather,
        })


if __name__ == "__main__":
    t1 = threading.Thread(target=ai_loop, daemon=True)
    t1.start()
    t2 = threading.Thread(target=weather_loop, daemon=True)
    t2.start()
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)
