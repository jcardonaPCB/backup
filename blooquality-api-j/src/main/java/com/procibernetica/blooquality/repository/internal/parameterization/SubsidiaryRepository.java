package com.procibernetica.blooquality.repository.internal.parameterization;

import com.procibernetica.blooquality.entity.internal.parameterization.Subsidiary;
import io.quarkus.hibernate.orm.panache.PanacheRepository;
import jakarta.enterprise.context.ApplicationScoped;

@ApplicationScoped
public class SubsidiaryRepository implements PanacheRepository<Subsidiary> {
}
