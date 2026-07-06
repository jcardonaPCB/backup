package com.procibernetica.blooquality.repository.internal.parameterization;

import com.procibernetica.blooquality.entity.internal.parameterization.FieldType;
import io.quarkus.hibernate.orm.panache.PanacheRepository;
import jakarta.enterprise.context.ApplicationScoped;

@ApplicationScoped
public class FieldTypeRepository implements PanacheRepository<FieldType> {
}
