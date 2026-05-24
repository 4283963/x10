# X10 MUD

纯文字的联机探险游戏。三个独立服务组成：

- `mud-gateway`（Java / Spring Boot）：WebSocket 网关，转发玩家指令给世界引擎，再把文字描述广播给同一世界里的所有人。
- `mud-world`（Python / Flask）：世界逻辑引擎。负责房间、怪物 AI、战斗与物品掉落。
- `mud-terminal`（HTML/CSS/JS）：命令行风格的网页终端，玩家在网页上输入指令。

## 架构

```
浏览器 (mud-terminal)  <--WebSocket-->  mud-gateway (:8080)  <--HTTP-->  mud-world (:5000)
```

- 浏览器只连网关的 `/ws`；所有指令都通过网关以 HTTP 转发给 `mud-world`。
- `mud-world` 对房间内的其它玩家产生的事件（说话、离开、进入、战斗、怪物主动袭击）通过 `POST /api/broadcast` 推回网关，网关以 WebSocket 广播到所有连接的前端。
- 所有玩家共享同一个世界（同一个 `mud-world` 进程），所以彼此可以看到对方。

## 运行

### 1. 启动世界引擎（Python）

```bash
cd mud-world
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
GATEWAY_URL=http://127.0.0.1:8080 python app.py
```

监听 `:5000`。

### 2. 启动网关（Java）

```bash
cd mud-gateway
./mvnw spring-boot:run
# 或
mvn spring-boot:run
```

监听 `:8080`。世界引擎地址默认是 `http://127.0.0.1:5000`，可在 `src/main/resources/application.yml` 中修改 `mud.world-url`。

### 3. 打开前端

直接用浏览器打开 `mud-terminal/index.html` 即可（WebSocket 会按同源连接 `:8080/ws`）。
若有跨域/协议限制，用一个简单的 HTTP 服务：

```bash
cd mud-terminal
python -m http.server 8081
# 打开 http://127.0.0.1:8081
```

## 玩法

1. 打开页面，按提示输入角色名加入游戏。
2. 使用指令探索世界：
   - `往北走` / `往南走` / `往东走` / `往西走` —— 移动
   - `看` —— 观察周围
   - `攻击 史莱姆` —— 攻击房间内的怪物（死亡会被送回广场）
   - `背包` —— 查看拾取的物品
   - `说 大家好` —— 房间内所有人都能看到
   - `状态` —— 查看自身 HP
   - `help` —— 帮助

3. 怪物有简单的 AI：如果同一房间有玩家，偶尔会主动袭击；击败的怪物 30 秒后重生。

## 目录结构

```
x10/
├── mud-gateway/     Spring Boot WebSocket 网关
├── mud-world/       Flask 世界引擎（房间 / 怪物 / AI / 掉落）
└── mud-terminal/    静态网页命令行终端
```
