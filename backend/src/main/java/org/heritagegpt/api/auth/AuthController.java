package org.heritagegpt.api.auth;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.validation.Valid;
import java.time.Duration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseCookie;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/auth")
public class AuthController {
    public static final String COOKIE = "HERITAGE_SESSION";
    private final AuthService auth;
    private final AuthProperties properties;
    private final CookieCsrfTokenRepository csrfRepository;

    public AuthController(AuthService auth, AuthProperties properties, CookieCsrfTokenRepository csrfRepository) {
        this.auth = auth; this.properties = properties; this.csrfRepository = csrfRepository;
    }

    @GetMapping("/csrf")
    public ResponseEntity<Void> csrf(CsrfToken token) {
        token.getToken(); // Force deferred CSRF token creation.
        return ResponseEntity.noContent().header(HttpHeaders.CACHE_CONTROL, "no-store").build();
    }

    @PostMapping("/register")
    public ResponseEntity<AuthDtos.UserProfile> register(@Valid @RequestBody AuthDtos.RegisterRequest body,
        HttpServletRequest request, HttpServletResponse response) {
        return session(auth.register(body), 201, request, response);
    }

    @PostMapping("/login")
    public ResponseEntity<AuthDtos.UserProfile> login(@Valid @RequestBody AuthDtos.LoginRequest body,
        HttpServletRequest request, HttpServletResponse response) {
        return session(auth.login(body), 200, request, response);
    }

    private ResponseEntity<AuthDtos.UserProfile> session(AuthService.Session session, int status,
        HttpServletRequest request, HttpServletResponse response) {
        // Rotate the CSRF cookie when changing authentication state.
        csrfRepository.saveToken(null, request, response);
        return ResponseEntity.status(status).header(HttpHeaders.SET_COOKIE, cookie(session.token(), properties.ttl()))
            .header(HttpHeaders.CACHE_CONTROL, "no-store").body(session.profile());
    }

    @GetMapping("/me")
    public ResponseEntity<AuthDtos.UserProfile> me(@AuthenticationPrincipal Jwt jwt) {
        return ResponseEntity.ok().header(HttpHeaders.CACHE_CONTROL, "no-store").body(auth.me(jwt.getSubject()));
    }

    @PostMapping("/logout")
    public ResponseEntity<Void> logout(@AuthenticationPrincipal Jwt jwt,
        HttpServletRequest request, HttpServletResponse response) {
        auth.logout(jwt);
        csrfRepository.saveToken(null, request, response);
        return ResponseEntity.noContent().header(HttpHeaders.SET_COOKIE, cookie("", Duration.ZERO))
            .header(HttpHeaders.CACHE_CONTROL, "no-store").build();
    }

    private String cookie(String token, Duration age) {
        return ResponseCookie.from(COOKIE, token).httpOnly(true).sameSite("Strict")
            .secure(properties.secureCookie()).path("/api").maxAge(age).build().toString();
    }
}
