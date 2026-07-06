package com.procibernetica.blooquality.sandbox.security;

import jakarta.enterprise.context.RequestScoped;

/**
 * Request-scoped bean that holds the sandbox user UUID and email for the current request.
 * This replaces SecurityIdentity for sandbox (unauthenticated) endpoints.
 * The UUID and email are extracted from the JWT token by the SandboxRequestFilter.
 */
@RequestScoped
public class SandboxContext {
    private String userUuid;
    private String email;

    public String getUserUuid() {
        return userUuid;
    }

    public void setUserUuid(String userUuid) {
        this.userUuid = userUuid;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    /**
     * @return the hardcoded tenant ID for sandbox users
     */
    public String getTenantId() {
        return "sandbox";
    }
}

