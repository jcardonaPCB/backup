package com.procibernetica.blooquality.metrics;

import com.procibernetica.blooquality.sandbox.security.SandboxContext;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.quarkus.security.identity.SecurityIdentity;
import jakarta.annotation.Priority;
import jakarta.inject.Inject;
import jakarta.interceptor.AroundInvoke;
import jakarta.interceptor.Interceptor;
import jakarta.interceptor.InvocationContext;

@Interceptor
@BlooCount
@Priority(Interceptor.Priority.APPLICATION)
public class TenantMetrics {
    @Inject
    MeterRegistry registry;

    @Inject
    SecurityIdentity identity;

    @Inject
    SandboxContext sandboxContext;

    @AroundInvoke
    public Object around(InvocationContext ctx) throws Exception {
        var counted = ctx.getMethod().getAnnotation(BlooCount.class);
        if (counted != null){
            var counter = Counter.builder(counted.name())
                    .tag("tenant", resolveTenant())
                    .tags(counted.tags())
                    .register(registry);
            counter.increment();
        }

        return ctx.proceed();
    }

    private String resolveTenant() {
        if (sandboxContext.getUserUuid() != null) {
            return sandboxContext.getTenantId();
        }
        String org = identity.getAttribute("org");
        return org != null ? org : "unknown";
    }
}
