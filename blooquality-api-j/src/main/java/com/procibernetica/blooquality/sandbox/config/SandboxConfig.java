package com.procibernetica.blooquality.sandbox.config;

import io.smallrye.config.ConfigMapping;
import io.smallrye.config.WithDefault;

@ConfigMapping(prefix = "sandbox")
public interface SandboxConfig {

    @WithDefault("sandbox")
    String tenantId();

    @WithDefault("tenant_data")
    String schema();

    @WithDefault("3145728") // 3MB
    long maxFileSize();

    @WithDefault("1")
    int maxTablesPerUser();

    JwtConfig jwt();


    interface JwtConfig {
        String secret();

        @WithDefault("3")
        int expirationHours();
    }
}

