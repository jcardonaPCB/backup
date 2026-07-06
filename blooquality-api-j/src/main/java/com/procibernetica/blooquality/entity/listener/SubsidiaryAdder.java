package com.procibernetica.blooquality.entity.listener;

import com.procibernetica.blooquality.entity.internal.BaseChildEntity;
import com.procibernetica.blooquality.entity.internal.BaseChildEntityOptional;
import com.procibernetica.blooquality.service.internal.parameterization.SubsidiaryService;
import io.quarkus.security.identity.SecurityIdentity;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.persistence.PrePersist;

import java.util.List;

@ApplicationScoped
public class SubsidiaryAdder {
    @Inject
    SecurityIdentity identity;
    @Inject
    SubsidiaryService subsidiaryService;

    /**
     * Add subsidiary automatically if:
     * - It is only one
     * - Is not an admin
     * @param entity the entity or {@link com.procibernetica.blooquality.entity.internal.BaseChildEntity}
     *               or {@link com.procibernetica.blooquality.entity.internal.BaseChildEntityOptional}
     * @apiNote Only 1 subsidiary autosupported at this time
     */
    @PrePersist
    public void addSubsidiary(Object entity){
        // Skip for anonymous/sandbox requests (no authenticated identity)
        if(this.identity.isAnonymous())
            return;

        if(this.identity.hasRole("admin"))
            return;

        List<Long> subsidiaries = this.identity.getAttribute("subsidiaries");
        if (subsidiaries == null || subsidiaries.isEmpty())
            return;

        if (entity instanceof BaseChildEntity e) {
            e.subsidiary = this.subsidiaryService.getSubsidiary(subsidiaries.getFirst());
        } else if (entity instanceof BaseChildEntityOptional e) {
            e.subsidiary = this.subsidiaryService.getSubsidiary(subsidiaries.getFirst());
        }
    }
}
