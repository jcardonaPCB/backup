package com.procibernetica.blooquality.entity.internal.parameterization;

import com.procibernetica.blooquality.entity.internal.BaseChildEntity;
import com.procibernetica.blooquality.entity.internal.rule.SourceRule;
import jakarta.persistence.*;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;

import java.util.List;
import java.util.Set;

@Entity
@Table(schema = "bq_internal")
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class Source extends BaseChildEntity {

    @Column(unique = true, nullable = false)
    public String name;
    @Column(unique = true, nullable = false)
    public String sourceTable;

    @OneToMany(mappedBy = "source", cascade = CascadeType.ALL)
    public List<SourceField> sourceFields;

    @ManyToMany(mappedBy = "sources")
    public Set<InformationAsset> informationAssets;

    @OneToMany(mappedBy = "source", cascade = CascadeType.ALL)
    public List<SourceRule> rules;

    @ManyToOne
    public Subsidiary subsidiary;
}
