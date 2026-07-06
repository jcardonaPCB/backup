package com.procibernetica.blooquality.sandbox.repository;

import com.procibernetica.blooquality.sandbox.entity.AutodiagnosisDetail;
import io.quarkus.hibernate.orm.panache.PanacheRepositoryBase;
import jakarta.enterprise.context.ApplicationScoped;

@ApplicationScoped
public class AutodiagnosisDetailRepository implements PanacheRepositoryBase<AutodiagnosisDetail, Long> {
}

