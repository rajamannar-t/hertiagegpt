package org.heritagegpt.api.auth;

import java.time.Duration;
import java.util.Base64;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties("heritage.auth")
public final class AuthProperties {
    private final SecretKey signingKey;
    private final Duration ttl;
    private final boolean secureCookie;

    public AuthProperties(String jwtSecret, Duration ttl, boolean secureCookie) {
        byte[] decoded;
        try { decoded = Base64.getDecoder().decode(jwtSecret == null ? "" : jwtSecret); }
        catch (IllegalArgumentException ex) { throw new IllegalArgumentException("HERITAGE_JWT_SECRET must be Base64"); }
        if (decoded.length < 32) throw new IllegalArgumentException("HERITAGE_JWT_SECRET must contain at least 32 random bytes");
        if (ttl == null || ttl.compareTo(Duration.ofMinutes(5)) < 0 || ttl.compareTo(Duration.ofHours(2)) > 0)
            throw new IllegalArgumentException("JWT TTL must be between 5 minutes and 2 hours");
        this.signingKey = new SecretKeySpec(decoded, "HmacSHA256");
        this.ttl = ttl;
        this.secureCookie = secureCookie;
    }
    public SecretKey signingKey() { return signingKey; }
    public Duration ttl() { return ttl; }
    public boolean secureCookie() { return secureCookie; }
}
