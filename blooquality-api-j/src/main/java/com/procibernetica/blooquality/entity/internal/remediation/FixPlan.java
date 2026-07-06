package com.procibernetica.blooquality.entity.internal.remediation;

import com.procibernetica.blooquality.entity.internal.BaseChildEntity;
import com.procibernetica.blooquality.entity.internal.diagnosis.Finding;
import com.procibernetica.blooquality.entity.internal.rule.Rule;
import jakarta.persistence.*;
import org.hibernate.annotations.JdbcType;
import org.hibernate.dialect.type.PostgreSQLEnumJdbcType;

@Entity
@Table(schema = "bq_internal")
public class FixPlan extends BaseChildEntity {
    @OneToOne(optional = false, cascade = CascadeType.ALL)
    @JoinColumn(nullable = false)
    public Finding finding;

    @ManyToOne(optional = false, cascade = CascadeType.ALL)
    @JoinColumn(nullable = false)
    public Rule fixRule;

    @Column(nullable = false)
    @JdbcType(PostgreSQLEnumJdbcType.class)
    public FixPlanActionType actionType;
    @Column(nullable = false)
    public String qualityManager;
    @Column(nullable = false)
    @JdbcType(PostgreSQLEnumJdbcType.class)
    public FixPlanPriority priority;
    @Column(nullable = false)
    @JdbcType(PostgreSQLEnumJdbcType.class)
    public FixPlanStatus status = FixPlanStatus.ANALYSIS;
    public String comments;
}
