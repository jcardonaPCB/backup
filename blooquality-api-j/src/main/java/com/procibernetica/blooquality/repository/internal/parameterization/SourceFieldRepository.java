package com.procibernetica.blooquality.repository.internal.parameterization;

import com.procibernetica.blooquality.entity.internal.parameterization.SourceField;
import io.quarkus.hibernate.orm.panache.PanacheRepository;
import jakarta.enterprise.context.ApplicationScoped;

@ApplicationScoped
public class SourceFieldRepository implements PanacheRepository<SourceField> {
}
