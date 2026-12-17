package org.heritagegpt.api.auth;

import com.nimbusds.jose.jwk.source.ImmutableSecret;
import jakarta.servlet.DispatcherType;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.Set;
import java.util.UUID;
import org.heritagegpt.api.RequestIdFilter;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.dao.DataAccessException;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.core.*;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.AnonymousAuthenticationFilter;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

@Configuration
@EnableConfigurationProperties(AuthProperties.class)
public class SecurityConfig {
    private static final Set<String> PUBLIC_API = Set.of("/api/health", "/api/ready", "/api/auth/csrf", "/api/auth/login", "/api/auth/register");

    @Bean PasswordEncoder passwordEncoder() { return new BCryptPasswordEncoder(12); }

    @Bean JwtEncoder jwtEncoder(AuthProperties properties) {
        return new NimbusJwtEncoder(new ImmutableSecret<>(properties.signingKey()));
    }

    @Bean JwtDecoder jwtDecoder(AuthProperties properties, UserRepository users) {
        NimbusJwtDecoder decoder = NimbusJwtDecoder.withSecretKey(properties.signingKey()).macAlgorithm(MacAlgorithm.HS256).build();
        OAuth2TokenValidator<Jwt> activeSession = jwt -> {
            try {
                if (jwt.getAudience() != null && jwt.getAudience().contains(AuthService.AUDIENCE) &&
                    jwt.getExpiresAt() != null && jwt.getIssuedAt() != null &&
                    validUuid(jwt.getId()) && validUuid(jwt.getSubject()) &&
                    users.activeSession(jwt.getId(), jwt.getSubject()))
                    return OAuth2TokenValidatorResult.success();
            } catch (DataAccessException ignored) {
                // Fail closed if the account database becomes unavailable.
            }
            return OAuth2TokenValidatorResult.failure(new OAuth2Error("invalid_token", "Invalid or expired session", null));
        };
        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(JwtValidators.createDefaultWithIssuer(AuthService.ISSUER), activeSession));
        return decoder;
    }

    private static boolean validUuid(String value) {
        try { return value != null && UUID.fromString(value).toString().equals(value); }
        catch (IllegalArgumentException ex) { return false; }
    }

    @Bean CookieCsrfTokenRepository csrfRepository(AuthProperties properties) {
        CookieCsrfTokenRepository repo = CookieCsrfTokenRepository.withHttpOnlyFalse();
        repo.setCookieCustomizer(cookie -> cookie.sameSite("Strict").secure(properties.secureCookie()).path("/"));
        return repo;
    }

    @Bean SecurityFilterChain security(HttpSecurity http, CookieCsrfTokenRepository csrfRepository, JwtDecoder decoder) throws Exception {
        http
            .csrf(csrf -> csrf.spa().csrfTokenRepository(csrfRepository))
            .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .requestCache(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .logout(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(a -> a
                .dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()
                .requestMatchers("/", "/index.html", "/assets/**", "/favicon.ico", "/v3/api-docs", "/v3/api-docs/**", "/swagger-ui.html", "/swagger-ui/**").permitAll()
                .requestMatchers(PUBLIC_API.toArray(String[]::new)).permitAll()
                .requestMatchers("/api/auth/logout").permitAll()
                .anyRequest().authenticated())
            .exceptionHandling(e -> e
                .authenticationEntryPoint((req, res, ex) -> writeError(req, res, 401, "AUTH_REQUIRED", "Please sign in again."))
                .accessDeniedHandler((req, res, ex) -> writeError(req, res, 403, "CSRF_REQUIRED", "Refresh the page and retry the request.")))
            // The bearer-token resource-server config exempts bearer-token requests
            // from CSRF. A JWT carried by a browser cookie MUST NOT be exempt.
            .addFilterBefore(new CookieJwtFilter(decoder), AnonymousAuthenticationFilter.class);
        return http.build();
    }

    private static final class CookieJwtFilter extends OncePerRequestFilter {
        private final JwtDecoder decoder;
        CookieJwtFilter(JwtDecoder decoder) { this.decoder = decoder; }

        @Override protected void doFilterInternal(HttpServletRequest request,
            HttpServletResponse response, FilterChain chain) throws ServletException, IOException {
            String token = resolveCookie(request);
            if (token != null && !token.isEmpty()) {
                try {
                    Jwt jwt = decoder.decode(token);
                    var context = SecurityContextHolder.createEmptyContext();
                    context.setAuthentication(new JwtAuthenticationToken(jwt, java.util.List.of()));
                    SecurityContextHolder.setContext(context);
                } catch (JwtException ex) {
                    SecurityContextHolder.clearContext();
                    // A stale cookie can be cleared by logout; no valid session will
                    // be revoked. All protected endpoints still reject the request.
                    if (!request.getRequestURI().equals(request.getContextPath() + "/api/auth/logout")) {
                        writeError(request, response, 401, "AUTH_REQUIRED", "Please sign in again.");
                        return;
                    }
                }
            }
            chain.doFilter(request, response);
        }
    }

    private static String resolveCookie(HttpServletRequest request) {
        // Public auth endpoints must remain usable after a JWT expires.
        String path = request.getRequestURI().substring(request.getContextPath().length());
        if (!path.startsWith("/api/") || PUBLIC_API.contains(path)) return null;
        Cookie[] cookies = request.getCookies();
        if (cookies != null) for (Cookie cookie : cookies)
            if (AuthController.COOKIE.equals(cookie.getName())) return cookie.getValue();
        return null;
    }

    private static void writeError(HttpServletRequest request, HttpServletResponse response, int status,
        String code, String message) throws IOException {
        String id = RequestIdFilter.id(request);
        // These values are server constants and a generated UUID, not user input.
        response.setStatus(status);
        response.setContentType("application/json");
        response.setCharacterEncoding("UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().write("{\"code\":\"" + code + "\",\"message\":\"" + message + "\",\"requestId\":\"" + (id == null ? "" : id) + "\"}");
    }
}
