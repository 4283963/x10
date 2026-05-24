package com.x10.mud.gateway;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.stereotype.Component;
import org.springframework.web.socket.CloseStatus;
import org.springframework.web.socket.TextMessage;
import org.springframework.web.socket.WebSocketSession;
import org.springframework.web.socket.handler.TextWebSocketHandler;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

@Component
public class MudSocketHandler extends TextWebSocketHandler {

    private final Map<String, WebSocketSession> sessions = new ConcurrentHashMap<>();
    private final Map<String, String> sessionToPlayer = new ConcurrentHashMap<>();
    private final ObjectMapper mapper = new ObjectMapper();
    private final HttpClient httpClient = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    private String worldUrl = "http://127.0.0.1:5000";

    public void setWorldUrl(String url) {
        this.worldUrl = url;
    }

    public Map<String, WebSocketSession> getSessions() {
        return sessions;
    }

    public Map<String, String> getSessionToPlayer() {
        return sessionToPlayer;
    }

    @Override
    public void afterConnectionEstablished(WebSocketSession session) {
        sessions.put(session.getId(), session);
    }

    @Override
    public void afterConnectionClosed(WebSocketSession session, CloseStatus status) {
        String playerId = sessionToPlayer.remove(session.getId());
        sessions.remove(session.getId());
        if (playerId != null) {
            try {
                HttpRequest req = HttpRequest.newBuilder()
                        .uri(URI.create(worldUrl + "/api/leave"))
                        .timeout(Duration.ofSeconds(3))
                        .header("Content-Type", "application/json")
                        .POST(HttpRequest.BodyPublishers.ofString(
                                mapper.writeValueAsString(Map.of("playerId", playerId))))
                        .build();
                httpClient.send(req, HttpResponse.BodyHandlers.discarding());
            } catch (Exception ignored) {
            }
        }
    }

    @Override
    protected void handleTextMessage(WebSocketSession session, TextMessage message) throws Exception {
        String payload = message.getPayload();
        if (payload == null || payload.isEmpty()) return;

        JsonNode node;
        try {
            node = mapper.readTree(payload);
        } catch (Exception e) {
            send(session, Map.of("type", "error", "lines", List.of("无法解析指令。")));
            return;
        }

        String type = node.path("type").asText("cmd");

        if ("join".equals(type)) {
            String name = node.path("name").asText("无名氏").trim();
            if (name.isEmpty()) name = "无名氏";
            String resp = postJson("/api/join", Map.of("name", name));
            JsonNode r;
            try {
                r = mapper.readTree(resp);
            } catch (Exception e) {
                send(session, Map.of("type", "error", "lines", List.of("世界引擎无响应。")));
                return;
            }
            String playerId = r.path("playerId").asText();
            sessionToPlayer.put(session.getId(), playerId);
            Map<String, Object> out = new HashMap<>();
            out.put("type", "joined");
            out.put("playerId", playerId);
            out.put("lines", r.path("lines"));
            if (r.has("sound") && !r.path("sound").isNull()) {
                out.put("sound", r.path("sound").asText());
            }
            send(session, out);
            return;
        }

        String playerId = sessionToPlayer.get(session.getId());
        if (playerId == null) {
            send(session, Map.of("type", "error", "lines", List.of("请先输入名字加入游戏。")));
            return;
        }

        String cmd = node.path("cmd").asText("").trim();
        if (cmd.isEmpty()) return;
        String resp = postJson("/api/cmd", Map.of("playerId", playerId, "cmd", cmd));
        JsonNode r;
        try {
            r = mapper.readTree(resp);
        } catch (Exception e) {
            send(session, Map.of("type", "error", "lines", List.of("世界引擎无响应。")));
            return;
        }
        Map<String, Object> out = new HashMap<>();
        out.put("type", "lines");
        out.put("lines", r.path("lines"));
        if (r.has("sound") && !r.path("sound").isNull()) {
            out.put("sound", r.path("sound").asText());
        }
        send(session, out);
    }

    private String postJson(String path, Map<String, Object> body) throws IOException, InterruptedException {
        HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create(worldUrl + path))
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(mapper.writeValueAsString(body)))
                .build();
        HttpResponse<String> res = httpClient.send(req, HttpResponse.BodyHandlers.ofString());
        return res.body();
    }

    public void send(WebSocketSession session, Object payload) {
        if (session == null) return;
        try {
            if (session.isOpen()) {
                String text = mapper.writeValueAsString(payload);
                synchronized (session) {
                    if (session.isOpen()) {
                        session.sendMessage(new TextMessage(text));
                    }
                }
            }
        } catch (Exception ignored) {
        }
    }

    public void broadcast(Object payload) {
        String text;
        try {
            text = mapper.writeValueAsString(payload);
        } catch (Exception e) {
            return;
        }
        List<WebSocketSession> snapshot = new ArrayList<>(sessions.values());
        for (WebSocketSession s : snapshot) {
            try {
                if (s != null && s.isOpen()) {
                    synchronized (s) {
                        if (s.isOpen()) {
                            s.sendMessage(new TextMessage(text));
                        }
                    }
                }
            } catch (Exception ignored) {
            }
        }
    }
}
