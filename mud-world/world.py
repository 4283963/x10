"""MUD 世界引擎：房间、怪物 AI、物品掉落。"""
from __future__ import annotations

import random
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


DIR_ALIASES = {
    "北": "north", "n": "north", "往北走": "north", "向北走": "north", "north": "north",
    "南": "south", "s": "south", "往南走": "south", "向南走": "south", "south": "south",
    "东": "east", "e": "east", "往东走": "east", "向东走": "east", "east": "east",
    "西": "west", "w": "west", "往西走": "west", "向西走": "west", "west": "west",
    "上": "up", "u": "up", "up": "up",
    "下": "down", "d": "down", "down": "down",
}

DIR_CN = {"north": "北", "south": "南", "east": "东", "west": "西", "up": "上", "down": "下"}


@dataclass
class Item:
    name: str
    desc: str = ""


@dataclass
class Monster:
    id: str
    name: str
    hp: int
    max_hp: int
    atk: int
    room_id: str
    loot_table: List[Item] = field(default_factory=list)
    alive: bool = True

    def take_damage(self, dmg: int) -> bool:
        self.hp -= dmg
        if self.hp <= 0:
            self.alive = False
            self.hp = 0
            return True
        return False


@dataclass
class Room:
    id: str
    name: str
    desc: str
    ambient: str = "silence"
    exits: Dict[str, str] = field(default_factory=dict)


@dataclass
class Player:
    id: str
    name: str
    room_id: str
    hp: int = 30
    max_hp: int = 30
    atk: int = 5
    inventory: List[Item] = field(default_factory=list)


def _meta(kind: str, room_id: str, text: str) -> dict:
    return {"__meta__": True, "kind": kind, "room_id": room_id, "text": text}


def _sound(room_id: str, sound: str) -> dict:
    return {"__meta__": True, "kind": "SOUND", "room_id": room_id, "text": "", "sound": sound}


WEATHER_DESCRIPTIONS = {
    "clear": "阳光明媚，万里无云。",
    "rain": "淅淅沥沥的雨下个不停，路面湿漉漉的。",
    "thunder": "雷声隆隆，电光在云层中闪烁。",
    "fog": "浓雾弥漫，视野变得模糊。",
}


WEATHER_SOUNDS = {
    "clear": None,
    "rain": "rain",
    "thunder": "thunder",
    "fog": "wind",
}


class World:
    def __init__(self):
        self.rooms: Dict[str, Room] = {}
        self.monsters: Dict[str, Monster] = {}
        self.players: Dict[str, Player] = {}
        self.lock = threading.RLock()
        self._next_id = 1
        self.weather: str = "clear"
        self._build_world()

    def _next(self):
        with self.lock:
            n = self._next_id
            self._next_id += 1
            return n

    def _build_world(self):
        r = {
            "town": Room("town", "新手村广场", "石板铺就的小广场，北面是一片绿色的森林，东边通向一条幽暗的洞穴入口。", ambient="town"),
            "forest": Room("forest", "迷雾森林", "参天古木间雾气缭绕，偶尔能听到生物的低吼。", ambient="forest"),
            "cave": Room("cave", "幽暗洞穴", "洞壁上长满发光的苔藓，空气湿润而冰冷。", ambient="cave"),
            "deep": Room("deep", "洞穴深处", "这里有一条地下暗河，远处闪烁着不明的光。", ambient="river"),
        }
        r["town"].exits = {"north": "forest", "east": "cave"}
        r["forest"].exits = {"south": "town"}
        r["cave"].exits = {"west": "town", "north": "deep"}
        r["deep"].exits = {"south": "cave"}
        self.rooms = r

        self.monsters["m1"] = Monster(
            "m1", "史莱姆", hp=10, max_hp=10, atk=2, room_id="forest",
            loot_table=[Item("粘液", "黏糊糊的史莱姆粘液。")],
        )
        self.monsters["m2"] = Monster(
            "m2", "大野狼", hp=20, max_hp=20, atk=4, room_id="forest",
            loot_table=[Item("狼牙", "锋利的狼牙。")],
        )
        self.monsters["m3"] = Monster(
            "m3", "蝙蝠", hp=8, max_hp=8, atk=3, room_id="cave",
            loot_table=[Item("蝠翼", "可以做装饰的翅膀。")],
        )
        self.monsters["m4"] = Monster(
            "m4", "石头巨人", hp=40, max_hp=40, atk=6, room_id="deep",
            loot_table=[Item("石头之心", "传说中的矿石。"), Item("金币", "闪闪发光的金币。")],
        )

    def add_player(self, name: str) -> Player:
        with self.lock:
            pid = f"p{self._next()}"
            p = Player(id=pid, name=name, room_id="town")
            self.players[pid] = p
            return p

    def remove_player(self, pid: str):
        with self.lock:
            self.players.pop(pid, None)

    def room_monsters(self, room_id: str) -> List[Monster]:
        return [m for m in self.monsters.values() if m.room_id == room_id and m.alive]

    def room_players(self, room_id: str, exclude: Optional[str] = None) -> List[Player]:
        return [p for p in self.players.values() if p.room_id == room_id and p.id != exclude]

    def describe_room(self, pid: str) -> List[Any]:
        with self.lock:
            p = self.players.get(pid)
            if not p:
                return ["你似乎不在这个世界中。"]
            room = self.rooms[p.room_id]
            lines: List[Any] = [f"—— {room.name} ——", room.desc]
            weather_desc = WEATHER_DESCRIPTIONS.get(self.weather)
            if weather_desc and p.room_id in ("town", "forest"):
                lines.append(weather_desc)
            exits = "、".join(DIR_CN[d] + " → " + self.rooms[r].name for d, r in room.exits.items())
            if exits:
                lines.append(f"出口：{exits}")
            ms = self.room_monsters(p.room_id)
            if ms:
                lines.append("在这里：" + "、".join(f"{m.name}(HP {m.hp}/{m.max_hp})" for m in ms))
            others = self.room_players(p.room_id, exclude=pid)
            if others:
                lines.append("你身边有：" + "、".join(o.name for o in others))
            ambient_sound = self._resolve_sound(room)
            if ambient_sound:
                lines.append(_sound(p.room_id, ambient_sound))
            return lines

    def _resolve_sound(self, room: Room) -> Optional[str]:
        weather_sound = WEATHER_SOUNDS.get(self.weather)
        if weather_sound and room.id in ("town", "forest"):
            return weather_sound
        return room.ambient if room.ambient != "silence" else None

    def parse_cmd(self, pid: str, text: str) -> List[Any]:
        with self.lock:
            p = self.players.get(pid)
            if not p:
                return ["你似乎不在这个世界中，重新加入试试。"]
            text = text.strip()
            if not text:
                return ["你想做什么？"]
            low = text.lower()

            if low in ("help", "帮助", "?", "h"):
                return [
                    "可用指令：",
                    "· 往北走/往南走/往东走/往西走 —— 移动",
                    "· look / 看 —— 观察周围",
                    "· 攻击 <怪物名> / attack <怪物名> —— 攻击",
                    "· 拾取 / pick —— 拾取地面物品",
                    "· 背包 / inventory / i —— 查看背包",
                    "· 说 <内容> / say <内容> —— 对房间里的人说话",
                    "· 状态 / status —— 查看自身状态",
                    "· help —— 帮助",
                ]

            if low in ("look", "看", "l"):
                return self.describe_room(pid)

            if low in ("status", "状态"):
                return [f"{p.name} HP {p.hp}/{p.max_hp} 攻击力 {p.atk} 在 {self.rooms[p.room_id].name}"]

            if low in ("inventory", "背包", "i"):
                if not p.inventory:
                    return ["背包是空的。"]
                return ["背包里有：" + "、".join(i.name for i in p.inventory)]

            if low in ("pick", "拾取", "捡"):
                return ["地面上暂时没有可以拾取的东西。击杀怪物可能掉落物品。"]

            if text.startswith("说") or low.startswith("say "):
                content = text[1:].strip() if text.startswith("说") else text[4:].strip()
                if not content:
                    return ["你想对大家说什么？"]
                return [_meta("SAY", p.room_id, f"{p.name} 说：{content}")]

            if low.startswith("攻击") or low.startswith("attack "):
                target_name = text[2:].strip() if text.startswith("攻击") else text[7:].strip()
                return self.attack(pid, target_name)

            for alias, direction in DIR_ALIASES.items():
                if low == alias or low == DIR_CN.get(direction, "") or low == f"往{DIR_CN.get(direction, '')}走" or low == f"向{DIR_CN.get(direction, '')}走":
                    return self.move(pid, direction)

            return [f"你不明白“{text}”是什么意思。试试 help 查看指令。"]

    def move(self, pid: str, direction: str) -> List[Any]:
        p = self.players[pid]
        room = self.rooms[p.room_id]
        nxt = room.exits.get(direction)
        if not nxt:
            return [f"那个方向没有路。"]
        old_room = p.room_id
        p.room_id = nxt
        new_room = self.rooms[nxt]
        result: List[Any] = [
            f"你向{DIR_CN.get(direction, direction)}走了过去。",
            _meta("LEAVE", old_room, f"{p.name} 向{DIR_CN.get(direction, direction)}离开了。"),
            _meta("ENTER", nxt, f"{p.name} 走了过来。"),
        ]
        ambient_sound = self._resolve_sound(new_room)
        if ambient_sound:
            result.append(_sound(nxt, ambient_sound))
        return result

    def attack(self, pid: str, target_name: str) -> List[Any]:
        p = self.players[pid]
        room = self.rooms[p.room_id]
        candidates = [m for m in self.monsters.values()
                      if m.room_id == room.id and m.alive and (target_name in m.name or m.name in target_name)]
        if not candidates:
            return [f"这里没有叫“{target_name}”的怪物。"]
        m = candidates[0]
        dmg = max(1, p.atk + random.randint(-1, 2))
        killed = m.take_damage(dmg)
        lines: List[Any] = [f"你对 {m.name} 造成 {dmg} 点伤害。"]
        if killed:
            lines.append(f"{m.name} 倒下了！")
            loot = self._roll_loot(m)
            if loot:
                p.inventory.extend(loot)
                lines.append(f"你获得了：{'、'.join(i.name for i in loot)}")
            lines.append(_meta("KILL", room.id, f"{p.name} 击败了 {m.name}！"))
            self._respawn_later(m)
        else:
            mdmg = max(1, m.atk + random.randint(-1, 1))
            p.hp = max(0, p.hp - mdmg)
            lines.append(f"{m.name} 反击，对你造成 {mdmg} 点伤害。")
            if p.hp <= 0:
                lines.append("你倒下了……但你被神奇地送回了新手村广场。")
                p.hp = p.max_hp
                p.room_id = "town"
                lines.append(_meta("DEATH", room.id, f"{p.name} 被 {m.name} 击倒，被送回了广场。"))
            else:
                lines.append(_meta("COMBAT", room.id, f"{p.name} 与 {m.name} 战斗中。"))
        return lines

    def _roll_loot(self, m: Monster) -> List[Item]:
        items: List[Item] = []
        for it in m.loot_table:
            if random.random() < 0.6:
                items.append(Item(it.name, it.desc))
        return items

    def _respawn_later(self, m: Monster):
        def run():
            time.sleep(30)
            with self.lock:
                m.hp = m.max_hp
                m.alive = True
        t = threading.Thread(target=run, daemon=True)
        t.start()

    def weather_tick(self) -> Optional[dict]:
        """随机改变天气，返回需要广播的天气事件（或 None）。"""
        with self.lock:
            if random.random() < 0.35:
                options = ["clear", "clear", "rain", "fog", "thunder"]
                new_weather = random.choice(options)
                if new_weather != self.weather:
                    old = self.weather
                    self.weather = new_weather
                    desc = WEATHER_DESCRIPTIONS.get(new_weather, "")
                    return {
                        "scope": "all",
                        "lines": [f"天气变化了：{desc}"],
                        "sound": WEATHER_SOUNDS.get(new_weather),
                    }
        return None

    def monster_ai_tick(self) -> List[dict]:
        events: List[dict] = []
        with self.lock:
            for m in list(self.monsters.values()):
                if not m.alive:
                    continue
                players_here = [p for p in self.players.values() if p.room_id == m.room_id]
                if not players_here:
                    continue
                if random.random() < 0.5:
                    target = random.choice(players_here)
                    dmg = max(1, m.atk + random.randint(-1, 1))
                    target.hp = max(0, target.hp - dmg)
                    events.append({
                        "scope": "room",
                        "room_id": m.room_id,
                        "lines": [f"{m.name} 袭击了 {target.name}，造成 {dmg} 点伤害。"],
                    })
                    if target.hp <= 0:
                        target.hp = target.max_hp
                        target.room_id = "town"
                        events.append({
                            "scope": "room",
                            "room_id": m.room_id,
                            "lines": [f"{target.name} 被 {m.name} 击倒，被送回了广场。"],
                        })
        return events
