package com.procibernetica.blooquality.sandbox.repository;

import com.procibernetica.blooquality.sandbox.entity.AutodiagnosisResult;
import io.quarkus.hibernate.orm.panache.PanacheRepositoryBase;
import jakarta.enterprise.context.ApplicationScoped;

@ApplicationScoped
public class AutodiagnosisResultRepository implements PanacheRepositoryBase<AutodiagnosisResult, Long> {
}

