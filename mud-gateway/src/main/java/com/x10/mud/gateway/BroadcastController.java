package com.x10.mud.gateway;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.web.bind.annotation.*;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

@RestController
@CrossOrigin
public class BroadcastController {

    private final MudSocketHandler handler;
    private final ObjectMapper mapper = new ObjectMapper();

    public BroadcastController(MudSocketHandler handler) {
        this.handler = handler;
    }

    @PostMapping("/api/broadcast")
    public Map<String, Object> broadcast(@RequestBody Map<String, Object> body) {
        Object lines = body.get("lines");
        Object from = body.get("from");
        Object scope = body.getOrDefault("scope", "all");
        Object sound = body.get("sound");

        Map<String, Object> payload = new HashMap<>();
        payload.put("type", "lines");
        payload.put("lines", lines == null ? List.of() : lines);
        if (from != null) {
            payload.put("from", from);
        }
        if (sound != null) {
            payload.put("sound", sound);
        }

        handler.broadcast(payload);
        return Map.of("ok", true);
    }
}
