package org.heritagegpt.api;

import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api")
public class ChatController {
    private final RagClient rag;

    public ChatController(RagClient rag) { this.rag = rag; }

    @GetMapping("/health")
    public Map<String, String> health() { return Map.of("status", "UP"); }

    @GetMapping("/ready")
    public ResponseEntity<Readiness> ready(HttpServletRequest request) {
        Readiness readiness = rag.readiness(RequestIdFilter.id(request));
        return ResponseEntity.status("UP".equals(readiness.status()) ? 200 : 503).body(readiness);
    }

    @PostMapping("/chat")
    public ChatResponse chat(@Valid @RequestBody ChatRequest body, HttpServletRequest request) {
        return rag.chat(body, RequestIdFilter.id(request));
    }
}
