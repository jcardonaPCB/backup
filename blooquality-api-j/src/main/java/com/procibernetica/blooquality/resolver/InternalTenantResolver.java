package com.procibernetica.blooquality.resolver;

import com.procibernetica.blooquality.controller.internal.jobs.InternalJobController;
import com.procibernetica.blooquality.sandbox.security.SandboxContext;
import io.quarkus.arc.profile.IfBuildProfile;
import io.quarkus.hibernate.orm.PersistenceUnitExtension;
import io.quarkus.hibernate.orm.runtime.tenant.TenantResolver;
import io.quarkus.runtime.LaunchMode;
import io.quarkus.security.identity.SecurityIdentity;
import io.vertx.ext.web.RoutingContext;
import jakarta.enterprise.context.RequestScoped;
import jakarta.inject.Inject;

@PersistenceUnitExtension
@RequestScoped
@IfBuildProfile(anyOf = {"prod", "dev"})
public class InternalTenantResolver implements TenantResolver {
    @Inject
    SecurityIdentity identity;

    @Inject
    SandboxContext sandboxContext;

    @Inject
    RoutingContext routingContext;

    @Override
    public String getDefaultTenantId() {
        // I didn't find a way to disable the default tenant, so to avoid bad requests to etcd, just throw an exception.
        // Ugly solution tbh but it works, if you find a way to disable it, handle it better
        if(LaunchMode.current().isDevOrTest()){
            // Added so tests dont fail
//            return "local";
            return "procibernetica";
        }
        else {
            throw new IllegalStateException("Default tenant is not implemented");
        }
    }

    @Override
    public String resolveTenantId() {
        // For sandbox (unauthenticated) requests, resolve to the sandbox tenant.
        // Check SandboxContext first (set by SandboxRequestFilter), then fall back to
        // anonymous identity check (only sandbox paths are @PermitAll, so anonymous = sandbox).
        if (sandboxContext.getUserUuid() != null) {
            return sandboxContext.getTenantId();
        }

        if (identity.isAnonymous()) {
            // Internal Spark pod callbacks (POST /internal/jobs/complete) are @PermitAll and
            // use a Google ID token — no Keycloak JWT, so identity is always anonymous here.
            // The Spark pod passes X-Bloo-Tenant so we can route to the correct tenant DB.
            String internalTenant = routingContext.request().getHeader(InternalJobController.BLOO_TENANT_HEADER);
            if (internalTenant != null && !internalTenant.isBlank()) {
                return internalTenant;
            }
            return "sandbox";
        }

        return this.identity.getAttribute("org");
    }
}
