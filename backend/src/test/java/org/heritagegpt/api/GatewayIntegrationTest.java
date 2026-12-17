package org.heritagegpt.api;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.*;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@ActiveProfiles("test")
@AutoConfigureMockMvc
class GatewayIntegrationTest {
    private static final AtomicReference<String> MODE = new AtomicReference<>("ok");
    private static final AtomicReference<String> LAST_BODY = new AtomicReference<>("");
    private static final AtomicInteger CHAT_CALLS = new AtomicInteger();
    private static final HttpServer UPSTREAM = server();

    @Autowired MockMvc mvc;
    private TestSession auth;
    private MockHttpServletRequestBuilder chat() { return auth.authorize(post("/api/chat")); }

    private static HttpServer server() {
        try {
            HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
            server.createContext("/internal/v1/ready", exchange -> {
                if (rejectProtocolUpgrade(exchange)) return;
                boolean ok = !"not-ready".equals(MODE.get());
                respond(exchange, ok ? 200 : 503,
                    ok ? """
                        {"status":"UP","indexedChunks":188,"missingCuratedRecords":0,"reason":null}
                        """ : """
                        {"status":"NOT_READY","indexedChunks":10,"missingCuratedRecords":20,"reason":"INDEX_INCOMPLETE"}
                        """);
            });
            server.createContext("/internal/v1/chat", exchange -> {
                if (rejectProtocolUpgrade(exchange)) return;
                CHAT_CALLS.incrementAndGet();
                LAST_BODY.set(new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
                if ("busy".equals(MODE.get())) {
                    respond(exchange, 503, "{\"message\":\"private-provider-detail\"}");
                    return;
                }
                if ("malformed".equals(MODE.get())) {
                    respond(exchange, 200, "{\"status\":\"success\"}");
                    return;
                }
                String id = "bad-id".equals(MODE.get()) ? "wrong" :
                    exchange.getRequestHeaders().getFirst("X-Request-ID");
                respond(exchange, 200, """
                    {"requestId":"%s","question":"బొర్రా గుహలు","answer":"పరీక్ష [SOURCE 1]",
                     "status":"success","answerLanguage":"telugu","retrievalQuery":"Borra Caves",
                     "retrievedCount":1,"generationAttempts":1,"queryResolutionAttempts":1,
                     "itinerary":false,"mapMarkers":[],"sources":[{"sourceNumber":1,
                     "title":"Borra Caves","sourceFile":"test.json","chunkId":"test_0",
                     "recordId":"test","excerpt":"Test evidence","sourcePublisher":"Test publisher"}]}
                    """.formatted(id));
            });
            server.start();
            return server;
        } catch (IOException e) { throw new IllegalStateException(e); }
    }

    // Model a strict HTTP/1.1 upstream that does not support h2c.
    private static boolean rejectProtocolUpgrade(HttpExchange exchange) throws IOException {
        if (!"HTTP/1.1".equals(exchange.getProtocol()) ||
            exchange.getRequestHeaders().containsKey("Upgrade") ||
            exchange.getRequestHeaders().containsKey("HTTP2-Settings")) {
            respond(exchange, 400, "{\"message\":\"HTTP upgrade not supported\"}");
            return true;
        }
        return false;
    }

    private static void respond(HttpExchange exchange, int status, String body) throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set("Content-Type", "application/json; charset=utf-8");
        exchange.sendResponseHeaders(status, bytes.length);
        try (var stream = exchange.getResponseBody()) { stream.write(bytes); }
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("heritage.rag.base-url", () -> "http://127.0.0.1:" + UPSTREAM.getAddress().getPort());
    }

    @BeforeEach void reset() throws Exception { MODE.set("ok"); CHAT_CALLS.set(0); LAST_BODY.set(""); auth = TestSession.register(mvc); }
    @AfterAll static void stop() { UPSTREAM.stop(0); }

    @Test void healthAndReadiness() throws Exception {
        mvc.perform(get("/api/health")).andExpect(status().isOk()).andExpect(jsonPath("$.status").value("UP"));
        mvc.perform(get("/api/ready")).andExpect(status().isOk()).andExpect(jsonPath("$.indexedChunks").value(188));
        MODE.set("not-ready");
        mvc.perform(get("/api/ready")).andExpect(status().isServiceUnavailable())
            .andExpect(jsonPath("$.missingCuratedRecords").value(20));
    }

    @Test void chatForwardsUnicodeAndPreservesCitations() throws Exception {
        var result = mvc.perform(chat().contentType("application/json").content("""
            {"question":"బొర్రా గుహలు","language":"telugu","topK":3,
             "filters":{"district":"Alluri"},"history":[{"query":"Araku","citedTitles":["Borra Caves"]}]}
            """)).andExpect(status().isOk())
            .andExpect(jsonPath("$.answer").value("పరీక్ష [SOURCE 1]"))
            .andExpect(jsonPath("$.sources[0].sourcePublisher").value("Test publisher"))
            .andExpect(jsonPath("$.sources[0].sourceNumber").value(1))
            .andExpect(jsonPath("$.mapMarkers").isArray()).andReturn();
        assertTrue(result.getResponse().getContentAsString().contains(result.getResponse().getHeader("X-Request-ID")));
        assertTrue(LAST_BODY.get().contains("బొర్రా గుహలు"));
        assertTrue(LAST_BODY.get().contains("\"topK\":3"));
        assertTrue(LAST_BODY.get().contains("\"citedTitles\":[\"Borra Caves\"]"));
        assertEquals(1, CHAT_CALLS.get());
    }

    @Test void validationNeverCallsRag() throws Exception {
        for (String body : new String[]{"{}", "{\"question\":\" \"}", "{\"question\":\"test\",\"topK\":11}",
                "{\"question\":\"test\",\"language\":\"hindi\"}",
                "{\"question\":\"test\",\"history\":[{\"query\":\"\"}]}",
                "{\"question\":\"test\",\"extra\":true}"}) {
            mvc.perform(chat().contentType("application/json").content(body))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.code").value("INVALID_REQUEST"));
        }
        assertEquals(0, CHAT_CALLS.get());
    }

    @Test void unavailableAndMalformedResponsesAreSafe() throws Exception {
        MODE.set("busy");
        mvc.perform(chat().contentType("application/json").content("{\"question\":\"test\"}"))
            .andExpect(status().isServiceUnavailable()).andExpect(jsonPath("$.code").value("RAG_UNAVAILABLE"))
            .andExpect(result -> assertFalse(result.getResponse().getContentAsString().contains("private-provider-detail")));
        for (String mode : new String[]{"malformed", "bad-id"}) {
            MODE.set(mode);
            mvc.perform(chat().contentType("application/json").content("{\"question\":\"test\"}"))
                .andExpect(status().isBadGateway()).andExpect(jsonPath("$.code").value("RAG_INVALID_RESPONSE"));
        }
    }

    @Test void openApiDocumentsChatRoute() throws Exception {
        mvc.perform(get("/v3/api-docs")).andExpect(status().isOk())
            .andExpect(jsonPath("$.paths['/api/chat'].post").exists());
    }
}
