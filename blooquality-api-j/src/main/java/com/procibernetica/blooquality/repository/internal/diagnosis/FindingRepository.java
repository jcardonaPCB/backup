package com.procibernetica.blooquality.repository.internal.diagnosis;

import com.procibernetica.blooquality.entity.internal.diagnosis.Finding;
import io.quarkus.hibernate.orm.panache.PanacheRepository;
import jakarta.enterprise.context.ApplicationScoped;

@ApplicationScoped
public class FindingRepository implements PanacheRepository<Finding> {
}
