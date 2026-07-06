package com.procibernetica.blooquality.repository.internal.rules;

import com.procibernetica.blooquality.entity.internal.rule.ExternalRule;
import io.quarkus.hibernate.orm.panache.PanacheRepositoryBase;
import jakarta.enterprise.context.ApplicationScoped;

import java.util.List;

@ApplicationScoped
public class ExternalRuleRepository implements PanacheRepositoryBase<ExternalRule, ExternalRule.ExternalRuleId> {

    public List<ExternalRule> getImportedRules(Long sourceId){
        return this.find("sf.source.id", sourceId).list();
    }
}
