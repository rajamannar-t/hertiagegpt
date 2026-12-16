package org.heritagegpt.api;

import java.net.SocketTimeoutException;
import java.net.http.HttpClient;
import java.net.http.HttpTimeoutException;
import java.util.Set;
import java.util.function.Supplier;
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
    private static final Set<String> STATUSES = Set.of("success", "no_context",
        "insufficient_evidence", "query_resolution_error", "llm_error", "citation_error", "language_error");
    private final RestClient client;

    public RagClient(RagProperties properties) {
        HttpClient http = HttpClient.newBuilder().connectTimeout(properties.connectTimeout())
            .followRedirects(HttpClient.Redirect.NEVER).build();
        JdkClientHttpRequestFactory factory = new JdkClientHttpRequestFactory(http);
        factory.setReadTimeout(properties.readTimeout());
        client = RestClient.builder().baseUrl(properties.baseUrl().toString())
            .requestFactory(factory).build();
    }

    public ChatResponse chat(ChatRequest request, String id) {
        ChatResponse result = call(() -> client.post().uri("/internal/v1/chat")
            .header(RequestIdFilter.HEADER, id).contentType(MediaType.APPLICATION_JSON)
            .body(request).retrieve().body(ChatResponse.class));
        if (result == null || !id.equals(result.requestId()) || result.status() == null ||
            !STATUSES.contains(result.status()) || result.answer() == null || result.answer().isBlank() ||
            result.sources() == null || result.mapMarkers() == null ||
            result.retrievedCount() < result.sources().size() ||
            !Set.of("english", "telugu").contains(result.answerLanguage() == null ? "" : result.answerLanguage())) {
            throw invalidResponse();
        }
        if ("success".equals(result.status())) {
            if (result.sources().isEmpty()) throw invalidResponse();
            for (int i = 0; i < result.sources().size(); i++) {
                if (result.sources().get(i) == null || result.sources().get(i).sourceNumber() != i + 1)
                    throw invalidResponse();
            }
        } else if (!result.sources().isEmpty() || !result.mapMarkers().isEmpty()) {
            throw invalidResponse();
        }
        return result;
    }

    public Readiness readiness(String id) {
        Readiness result = call(() -> client.get().uri("/internal/v1/ready")
            .header(RequestIdFilter.HEADER, id).retrieve()
            .onStatus(status -> status.value() == 503, (request, response) -> {})
            .body(Readiness.class));
        if (result == null || !("UP".equals(result.status()) || "NOT_READY".equals(result.status())) ||
            result.indexedChunks() < 0 || result.missingCuratedRecords() < 0) throw invalidResponse();
        return result;
    }

    private static <T> T call(Supplier<T> operation) {
        try {
            return operation.get();
        } catch (RestClientResponseException ex) {
            if (ex.getStatusCode().value() == 503) {
                throw new GatewayException(HttpStatus.SERVICE_UNAVAILABLE, "RAG_UNAVAILABLE",
                    "The RAG service is not ready or is busy.");
            }
            throw invalidResponse();
        } catch (ResourceAccessException ex) {
            for (Throwable cause = ex; cause != null; cause = cause.getCause()) {
                if (cause instanceof HttpTimeoutException || cause instanceof SocketTimeoutException) {
                    throw new GatewayException(HttpStatus.GATEWAY_TIMEOUT, "RAG_TIMEOUT",
                        "The RAG service did not respond in time.");
                }
            }
            throw new GatewayException(HttpStatus.SERVICE_UNAVAILABLE, "RAG_UNAVAILABLE",
                "The RAG service could not be reached.");
        } catch (RestClientException ex) {
            throw invalidResponse();
        }
    }

    private static GatewayException invalidResponse() {
        return new GatewayException(HttpStatus.BAD_GATEWAY, "RAG_INVALID_RESPONSE",
            "The RAG service returned an unexpected response.");
    }
}
