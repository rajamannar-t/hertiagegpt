package org.heritagegpt.api;

import java.net.SocketTimeoutException;
import java.net.http.HttpClient;
import java.net.http.HttpTimeoutException;
import java.util.Set;
import java.util.function.Supplier;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Service;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

@Service
public class RagClient {
    private static final Logger logger = LoggerFactory.getLogger(RagClient.class);
    private static final Set<String> STATUSES = Set.of("success", "no_context",
        "insufficient_evidence", "query_resolution_error", "llm_error", "citation_error", "language_error");
    private final RestClient client;

    public RagClient(RagProperties properties) {
        // Uvicorn serves HTTP/1.1; prevent JDK's cleartext HTTP/2 (h2c) upgrade.
        HttpClient http = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(properties.connectTimeout())
            .followRedirects(HttpClient.Redirect.NEVER).build();
        JdkClientHttpRequestFactory factory = new JdkClientHttpRequestFactory(http);
        factory.setReadTimeout(properties.readTimeout());
        client = RestClient.builder().baseUrl(properties.baseUrl().toString())
            .requestFactory(factory).build();
    }

    public ChatResponse chat(ChatRequest request, String id) {
        ChatResponse result = call(id, () -> client.post().uri("/internal/v1/chat")
            .header(RequestIdFilter.HEADER, id).contentType(MediaType.APPLICATION_JSON)
            .body(request).retrieve().body(ChatResponse.class));
        if (result == null || !id.equals(result.requestId()) || result.status() == null ||
            !STATUSES.contains(result.status()) || result.answer() == null || result.answer().isBlank() ||
            result.sources() == null || result.mapMarkers() == null ||
            result.retrievedCount() < result.sources().size() ||
            !Set.of("english", "telugu").contains(result.answerLanguage() == null ? "" : result.answerLanguage())) {
            throw invalidResponse(id);
        }
        if ("success".equals(result.status())) {
            if (result.sources().isEmpty()) throw invalidResponse(id);
            for (int i = 0; i < result.sources().size(); i++) {
                if (result.sources().get(i) == null || result.sources().get(i).sourceNumber() != i + 1)
                    throw invalidResponse(id);
            }
        } else if (!result.sources().isEmpty() || !result.mapMarkers().isEmpty()) {
            throw invalidResponse(id);
        }
        return result;
    }

    public Readiness readiness(String id) {
        Readiness result = call(id, () -> client.get().uri("/internal/v1/ready")
            .header(RequestIdFilter.HEADER, id).retrieve()
            .onStatus(status -> status.value() == 503, (request, response) -> {})
            .body(Readiness.class));
        if (result == null || !("UP".equals(result.status()) || "NOT_READY".equals(result.status())) ||
            result.indexedChunks() < 0 || result.missingCuratedRecords() < 0) throw invalidResponse(id);
        return result;
    }

    private static <T> T call(String id, Supplier<T> operation) {
        try {
            return operation.get();
        } catch (RestClientResponseException ex) {
            logger.warn("RAG request {}: upstream HTTP {}", id, ex.getStatusCode().value());
            if (ex.getStatusCode().value() == 503) {
                throw new GatewayException(HttpStatus.SERVICE_UNAVAILABLE, "RAG_UNAVAILABLE",
                    "The RAG service is not ready or is busy.");
            }
            throw invalidResponse(id);
        } catch (ResourceAccessException ex) {
            logger.warn("RAG request {}: upstream transport error ({})", id, ex.getClass().getSimpleName());
            for (Throwable cause = ex; cause != null; cause = cause.getCause()) {
                if (cause instanceof HttpTimeoutException || cause instanceof SocketTimeoutException) {
                    throw new GatewayException(HttpStatus.GATEWAY_TIMEOUT, "RAG_TIMEOUT",
                        "The RAG service did not respond in time.");
                }
            }
            throw new GatewayException(HttpStatus.SERVICE_UNAVAILABLE, "RAG_UNAVAILABLE",
                "The RAG service could not be reached.");
        } catch (RestClientException ex) {
            logger.warn("RAG request {}: upstream response decoding failed ({})", id, ex.getClass().getSimpleName());
            throw invalidResponse(id);
        }
    }

    private static GatewayException invalidResponse(String id) {
        logger.warn("RAG request {}: invalid upstream response", id);
        return new GatewayException(HttpStatus.BAD_GATEWAY, "RAG_INVALID_RESPONSE",
            "The RAG service returned an unexpected response.");
    }
}
