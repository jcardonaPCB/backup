package com.procibernetica.blooquality.security;

import io.quarkus.security.AuthenticationFailedException;
import io.quarkus.security.identity.AuthenticationRequestContext;
import io.quarkus.security.identity.SecurityIdentity;
import io.quarkus.security.identity.SecurityIdentityAugmentor;
import io.quarkus.security.runtime.QuarkusSecurityIdentity;
import io.smallrye.mutiny.Uni;
import jakarta.enterprise.context.ApplicationScoped;
import lombok.extern.jbosslog.JBossLog;
import org.eclipse.microprofile.jwt.JsonWebToken;

import java.util.Map;

/**
 * This bean extends the default behaviour of the quarkus security identity to map the bloo (keycloak) claims for easy
 * access and context, according to the quarkus docs {@link io.quarkus.oidc.TenantConfigResolver} should be overridden
 * for multitenancy but the examples only provide route multitenancy and I don't want to manually parse the jwt, so this is
 * a more easy approach
 */
@ApplicationScoped
@JBossLog
public class BlooIdentityAugmentor implements SecurityIdentityAugmentor {

    @Override
    public int priority() {
        return 100;
    }

    @Override
    public Uni<SecurityIdentity> augment(SecurityIdentity identity, AuthenticationRequestContext context) {
        var principal = identity.getPrincipal();
        if (principal instanceof JsonWebToken jwt) { // This distinction has to be done because of the devui,management (/metrics, etc) paths and testing mockups
            //noinspection unchecked Reason: This is the way keycloak returns the org with the ID of it, the key is the org name
            var orgClaim = (Map<String, String>) jwt.getClaim("org");
            if(!identity.hasRole("user")){
                return Uni.createFrom().failure(() -> new AuthenticationFailedException("User dont have access to bloocheck apis"));
            }
            if (orgClaim != null) {
                var b = QuarkusSecurityIdentity.builder(identity);
                var org = orgClaim.keySet().iterator().next();
                b.addAttribute("org", org);
                return Uni.createFrom().item(b.build());
            }
            // If the user don't have org cant access simply as that
            log.error("User dont have a claim, CHECK ACCESS or config");
            return Uni.createFrom().failure(() -> new AuthenticationFailedException(Map.of("status", "error", "message", "Missing org claim on jwt token")));
        } else {
            return Uni.createFrom().item(identity);
        }
    }
}
