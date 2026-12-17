package org.heritagegpt.api.auth;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public final class AuthDtos {
    private AuthDtos() {}
    public record RegisterRequest(
        @NotBlank @Size(max = 80) String displayName,
        @NotBlank @Email @Size(max = 254) String email,
        @NotBlank @Size(min = 12, max = 72) String password
    ) {
        public RegisterRequest {
            displayName = displayName == null ? null : displayName.strip();
            email = email == null ? null : email.strip().toLowerCase(java.util.Locale.ROOT);
        }
        @Override public String toString() { return "RegisterRequest[redacted]"; }
    }
    public record LoginRequest(
        @NotBlank @Email @Size(max = 254) String email,
        @NotBlank @Size(max = 72) String password
    ) {
        public LoginRequest {
            email = email == null ? null : email.strip().toLowerCase(java.util.Locale.ROOT);
        }
        @Override public String toString() { return "LoginRequest[redacted]"; }
    }
    public record UserProfile(String id, String displayName, String email) {}
}
