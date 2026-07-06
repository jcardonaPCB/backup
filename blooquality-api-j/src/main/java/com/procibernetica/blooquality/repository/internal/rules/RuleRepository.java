package com.procibernetica.blooquality.repository.internal.rules;

import com.procibernetica.blooquality.entity.internal.rule.Rule;
import com.procibernetica.blooquality.entity.internal.rule.RuleTypeEnum;
import io.quarkus.hibernate.orm.panache.PanacheRepository;
import io.quarkus.panache.common.Parameters;
import jakarta.enterprise.context.ApplicationScoped;

import java.util.List;

@ApplicationScoped
public class RuleRepository implements PanacheRepository<Rule> {

    /**
     * Brings all rules where the connection (directly or indireclty) matches the given source
     * @param type The rule type, this is to bring only diagnosis ones or both
     * @param sourceId the source to check
     * @return a list of rules
     */
    public List<Rule> getRulesForConfig(RuleTypeEnum type, Long sourceId){
        // TODO maybe this is optimizable
        return this.find("""
                SELECT DISTINCT r
                FROM Rule r
                WHERE r.status = 'ACTIVE'
                AND (
                    (:type = :diag AND r.type = :diag) OR
                    (:type = :rem AND  r.type IN (:rem, :diag))
                )
                AND (
                    EXISTS (
                        SELECT 1
                        FROM FieldRule fr
                        JOIN fr.sourceFields sf
                        WHERE sf.source.id = :sourceId
                    ) OR EXISTS (
                        SELECT 1
                        FROM SourceRule sr
                        WHERE sr.source.id = :sourceId
                    )
                    OR EXISTS (
                        SELECT 1
                        FROM PythonFunRule pfr
                        JOIN pfr.sourceFields sf
                        WHERE sf.source.id = :sourceId
                    )
                    OR EXISTS (
                        SELECT 1
                        FROM AIFunRule afr
                        JOIN afr.sourceFields sf
                        WHERE sf.source.id = :sourceId
                    )
                    OR EXISTS (
                        SELECT 1
                        FROM AIEnrichRule aer
                        JOIN aer.sourceFields sf
                        WHERE sf.source.id = :sourceId
                    )
                )
                """, Parameters.with("type", type).and("sourceId", sourceId)
                .and("diag", RuleTypeEnum.DIAGNOSIS).and("rem", RuleTypeEnum.REMEDIATION)).list();
    }



}
