package org.heritagegpt.api;

import jakarta.servlet.http.Cookie;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@ActiveProfiles("test")
@AutoConfigureMockMvc
class AuthIntegrationTest {
    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired PasswordEncoder passwords;

    private String signup(String email) {
        return """
            {"displayName":"Heritage Learner","email":"%s","password":"long-test-password"}
            """.formatted(email);
    }
    private String login(String email, String pwd) {
        return """
            {"email":"%s","password":"%s"}
            """.formatted(email, pwd);
    }

    @Test void unauthenticatedAndCsrfRequestsAreRejected() throws Exception {
        mvc.perform(get("/api/auth/me")).andExpect(status().isUnauthorized())
            .andExpect(jsonPath("$.code").value("AUTH_REQUIRED")).andExpect(header().exists("X-Request-ID"));
        mvc.perform(post("/api/chat").contentType("application/json").content("{\"question\":\"test\"}"))
            .andExpect(status().isForbidden());
        var csrf = TestSession.csrf(mvc);
        mvc.perform(TestSession.withCsrf(post("/api/chat"), csrf).contentType("application/json").content("{\"question\":\"test\"}"))
            .andExpect(status().isUnauthorized());
        mvc.perform(TestSession.withCsrf(post("/api/auth/register"), csrf)
            .contentType("application/json").content("{\"displayName\":\"N\",\"email\":\"invalid\",\"password\":\"short\"}"))
            .andExpect(status().isBadRequest());
    }

    @Test void registerHashLoginDuplicateAndRevocation() throws Exception {
        String email = "USER-" + UUID.randomUUID() + "@example.test";
        Cookie csrf = TestSession.csrf(mvc);
        var result = mvc.perform(TestSession.withCsrf(post("/api/auth/register"), csrf)
            .contentType("application/json").content(signup(email)))
            .andExpect(status().isCreated()).andExpect(jsonPath("$.email").value(email.toLowerCase(java.util.Locale.ROOT)))
            .andExpect(jsonPath("$.displayName").value("Heritage Learner"))
            .andExpect(jsonPath("$.token").doesNotExist()).andExpect(jsonPath("$.passwordHash").doesNotExist()).andReturn();
        String hash = jdbc.queryForObject("SELECT password_hash FROM heritage_users WHERE email = ?", String.class, email.toLowerCase(java.util.Locale.ROOT));
        assertNotEquals("long-test-password", hash);
        assertTrue(passwords.matches("long-test-password", hash));
        Cookie session = TestSession.cookie(result, "HERITAGE_SESSION");
        assertTrue(result.getResponse().getHeaders("Set-Cookie").stream().anyMatch(h ->
            h.startsWith("HERITAGE_SESSION=") && h.contains("HttpOnly") && h.contains("SameSite=Strict") && h.contains("Path=/api")));
        mvc.perform(get("/api/auth/me").cookie(session)).andExpect(status().isOk()).andExpect(jsonPath("$.email").value(email.toLowerCase(java.util.Locale.ROOT)));
        Cookie fresh = TestSession.csrf(mvc);
        mvc.perform(TestSession.withCsrf(post("/api/auth/register"), fresh)
            .contentType("application/json").content(signup(email))).andExpect(status().isConflict());
        mvc.perform(TestSession.withCsrf(post("/api/auth/login"), fresh)
            .contentType("application/json").content(login(email, "incorrect-password"))).andExpect(status().isUnauthorized());
        mvc.perform(TestSession.withCsrf(post("/api/auth/login"), fresh)
            .contentType("application/json").content(login("unknown@example.test", "incorrect-password")))
            .andExpect(status().isUnauthorized()).andExpect(jsonPath("$.code").value("INVALID_CREDENTIALS"));
        var signed = mvc.perform(TestSession.withCsrf(post("/api/auth/login"), fresh)
            .contentType("application/json").content(login(email, "long-test-password")))
            .andExpect(status().isOk()).andReturn();
        Cookie second = TestSession.cookie(signed, "HERITAGE_SESSION");
        Cookie afterLogin = TestSession.csrf(mvc);
        mvc.perform(post("/api/chat").cookie(second).contentType("application/json")
            .content("{\"question\":\"test\"}")).andExpect(status().isForbidden());
        mvc.perform(post("/api/chat").cookie(second, afterLogin).header("X-XSRF-TOKEN", "incorrect")
            .contentType("application/json").content("{\"question\":\"test\"}")).andExpect(status().isForbidden());
        mvc.perform(post("/api/auth/logout").cookie(second)).andExpect(status().isForbidden());
        mvc.perform(TestSession.withCsrf(post("/api/auth/logout").cookie(second), afterLogin)).andExpect(status().isNoContent());
        mvc.perform(get("/api/auth/me").cookie(second)).andExpect(status().isUnauthorized()); // replay must fail
        mvc.perform(get("/api/auth/me").cookie(session)).andExpect(status().isOk()); // other session remains valid
        mvc.perform(get("/api/auth/me").cookie(new Cookie("HERITAGE_SESSION", "not-a-jwt")))
            .andExpect(status().isUnauthorized());
    }
}
