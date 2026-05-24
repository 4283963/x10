(() => {
  const output = document.getElementById("output");
  const statusEl = document.getElementById("status");
  const form = document.getElementById("prompt");
  const input = document.getElementById("cmd");
  const soundBtn = document.getElementById("soundBtn");

  const WS_URL = (location.protocol === "https:" ? "wss://" : "ws://") +
    (location.hostname || "127.0.0.1") + ":8080/ws";

  const MAX_LINES = 500;

  let ws = null;
  let joined = false;
  let history = [];
  let hIdx = -1;

  let buffer = [];
  let flushScheduled = false;
  let needScroll = false;

  const sound = new SoundManager();

  soundBtn.addEventListener("click", async () => {
    await sound.unlock();
    const muted = sound.toggleMute();
    soundBtn.textContent = muted ? "🔇" : "🔊";
  });

  function scheduleFlush() {
    if (flushScheduled) return;
    flushScheduled = true;
    requestAnimationFrame(() => {
      flushScheduled = false;
      flushBuffer();
    });
  }

  function flushBuffer() {
    if (buffer.length === 0) return;
    const frag = document.createDocumentFragment();
    for (const { text, cls } of buffer) {
      const span = document.createElement("span");
      if (cls) span.className = cls;
      span.textContent = text;
      frag.appendChild(span);
      frag.appendChild(document.createElement("br"));
    }
    buffer.length = 0;
    output.appendChild(frag);
    trimLines();
    if (needScroll) {
      needScroll = false;
      output.scrollTop = output.scrollHeight;
    }
  }

  function trimLines() {
    const brs = output.getElementsByTagName("br");
    const excess = brs.length - MAX_LINES;
    if (excess <= 0) return;
    let removed = 0;
    while (removed < excess && output.firstChild) {
      output.removeChild(output.firstChild);
      removed++;
    }
  }

  function print(text, cls = "") {
    buffer.push({ text: String(text), cls });
    needScroll = true;
    scheduleFlush();
  }

  function printLines(lines, cls = "") {
    if (!Array.isArray(lines)) lines = [lines];
    for (const l of lines) buffer.push({ text: String(l), cls });
    needScroll = true;
    scheduleFlush();
  }

  function setStatus(text, ok) {
    statusEl.textContent = text;
    statusEl.style.color = ok ? "var(--accent)" : "var(--error)";
  }

  function handleSound(tag) {
    if (!tag) return;
    sound.unlock().then(() => sound.play(tag));
  }

  function connect() {
    print("正在连接网关 " + WS_URL + " ...", "sys");
    ws = new WebSocket(WS_URL);
    ws.onopen = () => {
      setStatus("已连接 · 请输入名字加入游戏", true);
      print("已连接。请输入你的角色名：", "sys");
    };
    ws.onclose = () => {
      setStatus("已断开，3 秒后重连...", false);
      joined = false;
      setTimeout(connect, 3000);
    };
    ws.onerror = () => print("连接出现错误。", "err");
    ws.onmessage = (e) => {
      let msg;
      try {
        msg = JSON.parse(e.data);
      } catch {
        return;
      }
      if (!msg || typeof msg.type !== "string") return;
      if (msg.sound) handleSound(msg.sound);
      if (msg.type === "joined") {
        joined = true;
        setStatus("已加入 · " + (msg.playerId || ""), true);
        printLines(msg.lines || []);
      } else if (msg.type === "lines") {
        printLines(msg.lines || [], msg.from ? "from" : "");
      } else if (msg.type === "error") {
        printLines(msg.lines || [], "err");
      }
    };
  }

  function send(obj) {
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      print("尚未连接，无法发送指令。", "err");
      return false;
    }
    try {
      ws.send(JSON.stringify(obj));
    } catch {
      print("发送失败。", "err");
      return false;
    }
    return true;
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    history.push(text);
    hIdx = history.length;
    input.value = "";

    sound.unlock();

    if (!joined) {
      if (send({ type: "join", name: text })) {
        print("你报名为：" + text, "sys");
      }
      return;
    }

    if (text === "clear" || text === "cls") {
      output.innerHTML = "";
      buffer.length = 0;
      return;
    }
    if (text === "quit" || text === "exit") {
      print("再见！刷新页面重新进入。", "sys");
      ws && ws.close();
      return;
    }
    print("> " + text, "sys");
    send({ type: "cmd", cmd: text });
  });

  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowUp") {
      if (history.length === 0) return;
      hIdx = Math.max(0, hIdx - 1);
      input.value = history[hIdx] || "";
      e.preventDefault();
    } else if (e.key === "ArrowDown") {
      if (history.length === 0) return;
      hIdx = Math.min(history.length, hIdx + 1);
      input.value = history[hIdx] || "";
      e.preventDefault();
    }
  });

  connect();
})();
