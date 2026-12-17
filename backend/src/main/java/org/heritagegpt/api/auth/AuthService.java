package org.heritagegpt.api.auth;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.heritagegpt.api.GatewayException;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AuthService {
    public static final String ISSUER = "heritagegpt";
    public static final String AUDIENCE = "heritagegpt-api";
    private final UserRepository repository;
    private final PasswordEncoder passwords;
    private final JwtEncoder encoder;
    private final AuthProperties properties;
    private final String dummyHash;

    public AuthService(UserRepository repository, PasswordEncoder passwords, JwtEncoder encoder, AuthProperties properties) {
        this.repository = repository; this.passwords = passwords; this.encoder = encoder; this.properties = properties;
        this.dummyHash = passwords.encode(UUID.randomUUID().toString());
    }

    record Session(AuthDtos.UserProfile profile, String token) {
        @Override public String toString() { return "Session[redacted]"; }
    }

    @Transactional
    public Session register(AuthDtos.RegisterRequest request) {
        validatePasswordBytes(request.password());
        String hash = passwords.encode(request.password());
        try {
            return issue(repository.insert(request.email(), request.displayName(), hash));
        } catch (DuplicateKeyException ex) {
            throw new GatewayException(HttpStatus.CONFLICT, "EMAIL_IN_USE", "Unable to create an account with these details. Try signing in.");
        }
    }

    @Transactional
    public Session login(AuthDtos.LoginRequest request) {
        validatePasswordBytes(request.password());
        var user = repository.findByEmail(request.email());
        // Hash verification is also performed when no user is found.
        boolean valid = passwords.matches(request.password(), user.map(UserRepository.User::passwordHash).orElse(dummyHash));
        if (user.isEmpty() || !valid) throw new GatewayException(HttpStatus.UNAUTHORIZED, "INVALID_CREDENTIALS", "Incorrect email or password.");
        return issue(user.get());
    }

    private static void validatePasswordBytes(String password) {
        // BCrypt has a 72-byte limit, not a 72-character limit.
        if (password.getBytes(StandardCharsets.UTF_8).length > 72)
            throw new GatewayException(HttpStatus.BAD_REQUEST, "INVALID_REQUEST", "Password must be at most 72 UTF-8 bytes.");
    }

    private Session issue(UserRepository.User user) {
        Instant now = Instant.now();
        Instant expires = now.plus(properties.ttl());
        String sessionId = UUID.randomUUID().toString();
        JwtClaimsSet claims = JwtClaimsSet.builder().issuer(ISSUER).audience(List.of(AUDIENCE))
            .subject(user.id()).id(sessionId).issuedAt(now).notBefore(now).expiresAt(expires).build();
        String token = encoder.encode(JwtEncoderParameters.from(JwsHeader.with(MacAlgorithm.HS256).build(), claims)).getTokenValue();
        repository.openSession(sessionId, user.id(), expires);
        return new Session(user.profile(), token);
    }

    public AuthDtos.UserProfile me(String id) {
        return repository.profile(id).orElseThrow(() ->
            new GatewayException(HttpStatus.UNAUTHORIZED, "AUTH_REQUIRED", "Please sign in."));
    }

    public void logout(Jwt jwt) {
        if (jwt != null) repository.revoke(jwt.getId(), jwt.getSubject());
    }
}
