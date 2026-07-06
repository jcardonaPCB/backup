package com.procibernetica.blooquality.entity.internal.parameterization;

import com.procibernetica.blooquality.entity.config.CronJob;
import com.procibernetica.blooquality.entity.internal.BaseChildEntity;
import com.procibernetica.blooquality.entity.internal.diagnosis.Finding;
import jakarta.persistence.*;
import org.hibernate.annotations.JdbcType;
import org.hibernate.dialect.type.PostgreSQLEnumJdbcType;

import java.util.List;
import java.util.Set;

@Entity
@Table(schema = "bq_internal")
public class InformationAsset extends BaseChildEntity {
    @Column(unique = true, nullable = false)
    public String name;
    @Column(nullable = false)
    @JdbcType(PostgreSQLEnumJdbcType.class)
    public InformationAssetClassificationType classificationType;
    @JdbcType(PostgreSQLEnumJdbcType.class)
    @Column(nullable = false)
    public InformationAssetConfidentiality confidentiality;
    @Column(nullable = false)
    public String custodian; //Who is in charge of that asset
    @JdbcType(PostgreSQLEnumJdbcType.class)
    @Column(nullable = false)
    public InformationAssetIntegrity integrity;
    @Column(nullable = false)
    public String dependency; //Area or section who is in charge of this asset
    @JdbcType(PostgreSQLEnumJdbcType.class)
    @Column(nullable = false, columnDefinition = "information_asset_format")
    public InformationAssetFormat format;
    @JdbcType(PostgreSQLEnumJdbcType.class)
    @Column(nullable = false)
    public InformationAssetLanguage language;
    @JdbcType(PostgreSQLEnumJdbcType.class)
    @Column(nullable = false)
    public UpdateFrequency updateFrequency;

    @ManyToMany
    @JoinTable(
            schema = "bq_internal"
    )
    public Set<Source> sources;

    @OneToMany(mappedBy = "informationAsset", cascade = CascadeType.ALL)
    public List<CronJob> cronJobs;
    @OneToMany(mappedBy = "informationAsset", cascade = CascadeType.ALL)
    public List<Finding> findings;


}
