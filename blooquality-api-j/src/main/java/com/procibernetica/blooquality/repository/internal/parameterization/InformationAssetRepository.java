package com.procibernetica.blooquality.repository.internal.parameterization;

import com.procibernetica.blooquality.entity.internal.parameterization.InformationAsset;
import io.quarkus.hibernate.orm.panache.PanacheRepository;
import jakarta.enterprise.context.ApplicationScoped;

@ApplicationScoped
public class InformationAssetRepository implements PanacheRepository<InformationAsset> {
}
