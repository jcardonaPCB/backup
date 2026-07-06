package com.procibernetica.blooquality.interceptor;

import com.procibernetica.blooquality.annotations.ApplySessionFilter;
import io.quarkus.hibernate.orm.panache.Panache;
import io.quarkus.security.identity.SecurityIdentity;
import jakarta.annotation.Priority;
import jakarta.inject.Inject;
import jakarta.interceptor.AroundInvoke;
import jakarta.interceptor.Interceptor;
import jakarta.interceptor.InvocationContext;
import jakarta.ws.rs.ForbiddenException;

import java.util.List;

@ApplySessionFilter()
@Interceptor
@Priority(Interceptor.Priority.APPLICATION)
public class SessionFilterInterceptor {

    @Inject
    SecurityIdentity identity;

    @AroundInvoke
    public Object applyFilter(InvocationContext ctx) throws Exception {
        var sessionFilter = ctx.getMethod().getAnnotation(ApplySessionFilter.class);
        if (sessionFilter == null || identity.hasRole("admin")){
            return ctx.proceed();
        }
        var session = Panache.getSession();
        var filter = session.getEnabledFilter(sessionFilter.name());
        if (filter == null) {
            // this is to make the call to the interceptor idempotent
            List<Long> subsidiaries = this.identity.getAttribute("subsidiaries");
            if (subsidiaries == null) {
                throw new ForbiddenException("User has no assigned subsidiaries");
            }
            session.enableFilter(sessionFilter.name())
                    .setParameterList("subsidiaries", subsidiaries);
        }
        return ctx.proceed();
    }

}
