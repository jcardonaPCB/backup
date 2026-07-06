package com.procibernetica.blooquality.entity.internal.diagnosis;

import com.procibernetica.blooquality.entity.internal.BaseChildEntity;
import com.procibernetica.blooquality.entity.internal.parameterization.InformationAsset;
import com.procibernetica.blooquality.entity.internal.parameterization.SourceField;
import com.procibernetica.blooquality.entity.internal.remediation.FixPlan;
import com.procibernetica.blooquality.entity.internal.rule.Rule;
import jakarta.persistence.*;
import org.hibernate.annotations.JdbcType;
import org.hibernate.dialect.type.PostgreSQLEnumJdbcType;

import java.time.LocalDate;

@Entity
@Table(schema = "bq_internal")
public class Finding extends BaseChildEntity {
    @Column(nullable = false, unique = true)
    public String name;
    @Column(nullable = false)
    public String description; //What was found
    @Column(nullable = false)
    public String analysis; //what/how is going to be fixed
    @Column(nullable = false)
    public LocalDate date;
    @Column(nullable = false)
    @JdbcType(PostgreSQLEnumJdbcType.class)
    public FindingStatus status = FindingStatus.ACTIVE;

    @ManyToOne(optional = false)
    @JoinColumn(nullable = false)
    public InformationAsset informationAsset;

    @ManyToOne(optional = false)
    @JoinColumn(nullable = false)
    public Rule rule;

    @ManyToOne(optional = false)
    @JoinColumn(nullable = false)
    public SourceField sourceField;

    @OneToOne(mappedBy = "finding")
    public FixPlan fixPlan;

}
