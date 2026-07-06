package com.procibernetica.blooquality.entity.internal.parameterization;

import com.procibernetica.blooquality.entity.internal.BaseEntity;
import jakarta.persistence.*;
import jakarta.persistence.CascadeType;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;
import org.hibernate.annotations.*;

import java.util.List;

@Entity
@Table(schema = "bq_internal")
@Builder
@NoArgsConstructor
@AllArgsConstructor
@FilterDef(
        name = "subsidiary",
        parameters = @ParamDef(name = "subsidiaries", type = Long.class),
        applyToLoadByKey = true
)
@Filter(
        name = "subsidiary",
        condition = "( id IN (:subsidiaries) )"
)
public class Subsidiary extends BaseEntity {
    @Column(nullable = false, unique = true)
    public String name;
    @Column(nullable = false, unique = true)
    public String nit;
    @Column(nullable = false)
    public String contact;

    @OneToMany(mappedBy = "subsidiary", cascade = CascadeType.ALL)
    public List<Source> sources;

    // This is really a ManyToMany Relation, the thing is the Subsidiary Users is the ManyToMany Table, there are no
    // User table
    @OneToMany(mappedBy = "subsidiary", cascade = CascadeType.ALL, orphanRemoval = true)
    @OnDelete(action = OnDeleteAction.CASCADE)
    public List<SubsidiaryUsers> users;

    @OneToMany(mappedBy = "subsidiary", cascade = CascadeType.ALL)
    public List<InformationAsset> informationAssets;
}
