package com.x10.mud.gateway;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.socket.config.annotation.EnableWebSocket;
import org.springframework.web.socket.config.annotation.WebSocketConfigurer;
import org.springframework.web.socket.config.annotation.WebSocketHandlerRegistry;

@Configuration
@EnableWebSocket
public class WebSocketConfig implements WebSocketConfigurer {

    private final MudSocketHandler mudSocketHandler;

    public WebSocketConfig(MudSocketHandler mudSocketHandler) {
        this.mudSocketHandler = mudSocketHandler;
    }

    @Override
    public void registerWebSocketHandlers(WebSocketHandlerRegistry registry) {
        registry.addHandler(mudSocketHandler, "/ws").setAllowedOrigins("*");
    }
}
