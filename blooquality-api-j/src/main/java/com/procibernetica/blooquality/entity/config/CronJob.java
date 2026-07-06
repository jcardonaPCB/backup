package com.procibernetica.blooquality.entity.config;

import com.procibernetica.blooquality.entity.internal.BaseChildEntity;
import com.procibernetica.blooquality.entity.internal.parameterization.InformationAsset;
import jakarta.persistence.*;
import org.hibernate.annotations.JdbcType;
import org.hibernate.dialect.type.PostgreSQLEnumJdbcType;

@Entity
@Table(schema = "bq_internal")
public class CronJob extends BaseChildEntity {
    @Column(nullable = false)
    @JdbcType(PostgreSQLEnumJdbcType.class)
    public CronJobType type;
    @Column(nullable = false)
    @JdbcType(PostgreSQLEnumJdbcType.class)
    public CronJobFrequency frequency;
    @Column(nullable = false)
    @JdbcType(PostgreSQLEnumJdbcType.class)
    public CronJobStatus status;

    @ManyToOne
    @JoinColumn(nullable = false)
    public InformationAsset informationAsset;
}
