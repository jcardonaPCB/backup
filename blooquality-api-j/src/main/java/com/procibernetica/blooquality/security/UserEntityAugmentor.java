package com.procibernetica.blooquality.security;

import com.procibernetica.blooquality.service.internal.parameterization.SubsidiaryService;
import io.quarkus.security.identity.AuthenticationRequestContext;
import io.quarkus.security.identity.SecurityIdentity;
import io.quarkus.security.identity.SecurityIdentityAugmentor;
import io.quarkus.security.runtime.QuarkusSecurityIdentity;
import io.smallrye.mutiny.Uni;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import org.eclipse.microprofile.jwt.JsonWebToken;

import java.util.UUID;

@ApplicationScoped
public class UserEntityAugmentor implements SecurityIdentityAugmentor {

    @Inject
    SubsidiaryService subsidiaryService;

    @Override
    public Uni<SecurityIdentity> augment (SecurityIdentity identity, AuthenticationRequestContext context){
        var principal = identity.getPrincipal();
        if (principal instanceof JsonWebToken) {
            if (identity.hasRole("admin")) {
                return Uni.createFrom().item(identity);
            }
            QuarkusSecurityIdentity.Builder builder = QuarkusSecurityIdentity.builder(identity);
            return context.runBlocking(() -> {
                var subsidiaries = this.subsidiaryService.getUserSubsidiaries(UUID.fromString(identity.getPrincipal().getName()), identity.getAttribute("org"));
                builder.addAttribute("subsidiaries", subsidiaries);
                return builder.build();
            }); // Hibernate is blocking so this is a must
        } else{
            return Uni.createFrom().item(identity);
        }
    }

    @Override
    public int priority() {
        return 50;
    }
}
