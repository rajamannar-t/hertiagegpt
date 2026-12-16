package org.heritagegpt.api;

import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties("heritage.rag")
public record RagProperties(URI baseUrl, Duration connectTimeout, Duration readTimeout) {
    public RagProperties {
        if (baseUrl == null || baseUrl.getHost() == null ||
            !("http".equals(baseUrl.getScheme()) || "https".equals(baseUrl.getScheme())) ||
            baseUrl.getUserInfo() != null || baseUrl.getQuery() != null ||
            baseUrl.getFragment() != null ||
            !(baseUrl.getPath().isEmpty() || "/".equals(baseUrl.getPath()))) {
            throw new IllegalArgumentException("heritage.rag.base-url must be an HTTP(S) origin");
        }
        if (connectTimeout == null || readTimeout == null ||
            connectTimeout.isNegative() || connectTimeout.isZero() ||
            readTimeout.isNegative() || readTimeout.isZero()) {
            throw new IllegalArgumentException("RAG timeouts must be positive");
        }
    }
}
