package org.heritagegpt.api.auth;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class UserRepository {
    private final JdbcTemplate jdbc;

    public UserRepository(JdbcTemplate jdbc) { this.jdbc = jdbc; }

    record User(String id, String email, String displayName, String passwordHash) {
        AuthDtos.UserProfile profile() { return new AuthDtos.UserProfile(id, displayName, email); }
        @Override public String toString() { return "User[id=" + id + "]"; }
    }

    Optional<User> findByEmail(String email) {
        return jdbc.query("SELECT id, email, display_name, password_hash FROM heritage_users WHERE email = ?",
            (rs, n) -> new User(rs.getString("id"), rs.getString("email"), rs.getString("display_name"), rs.getString("password_hash")),
            email).stream().findFirst();
    }

    Optional<AuthDtos.UserProfile> profile(String id) {
        return jdbc.query("SELECT id, display_name, email FROM heritage_users WHERE id = ?",
            (rs, n) -> new AuthDtos.UserProfile(rs.getString("id"), rs.getString("display_name"), rs.getString("email")),
            id).stream().findFirst();
    }

    User insert(String email, String displayName, String passwordHash) {
        String id = UUID.randomUUID().toString();
        jdbc.update("INSERT INTO heritage_users (id, email, display_name, password_hash) VALUES (?, ?, ?, ?)",
            id, email, displayName, passwordHash);
        return new User(id, email, displayName, passwordHash);
    }

    void openSession(String id, String userId, Instant expiresAt) {
        // Clean expired rows when users log in; no plaintext JWT is stored.
        jdbc.update("DELETE FROM auth_sessions WHERE expires_at <= CURRENT_TIMESTAMP");
        jdbc.update("INSERT INTO auth_sessions (id, user_id, expires_at) VALUES (?, ?, ?)",
            id, userId, Timestamp.from(expiresAt));
    }

    boolean activeSession(String id, String userId) {
        Integer count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM auth_sessions WHERE id = ? AND user_id = ? AND revoked_at IS NULL AND expires_at > CURRENT_TIMESTAMP",
            Integer.class, id, userId);
        return count != null && count == 1;
    }

    void revoke(String sessionId, String userId) {
        jdbc.update("UPDATE auth_sessions SET revoked_at = CURRENT_TIMESTAMP WHERE id = ? AND user_id = ? AND revoked_at IS NULL",
            sessionId, userId);
    }
}
