package com.procibernetica.blooquality.repository.internal.rules;

import com.procibernetica.blooquality.entity.internal.rule.RuleType;
import io.quarkus.hibernate.orm.panache.PanacheRepository;
import jakarta.enterprise.context.ApplicationScoped;

@ApplicationScoped
public class RuleTypeRepository implements PanacheRepository<RuleType> {
}
