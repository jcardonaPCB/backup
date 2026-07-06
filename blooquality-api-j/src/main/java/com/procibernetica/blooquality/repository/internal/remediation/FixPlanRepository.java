package com.procibernetica.blooquality.repository.internal.remediation;

import com.procibernetica.blooquality.entity.internal.remediation.FixPlan;
import io.quarkus.hibernate.orm.panache.PanacheRepository;
import jakarta.enterprise.context.ApplicationScoped;

@ApplicationScoped
public class FixPlanRepository implements PanacheRepository<FixPlan> {
}
