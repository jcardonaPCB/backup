package com.procibernetica.blooquality.sandbox.repository;

import com.procibernetica.blooquality.sandbox.entity.DiagnosisResult;
import io.quarkus.hibernate.orm.panache.PanacheRepositoryBase;
import jakarta.enterprise.context.ApplicationScoped;

@ApplicationScoped
public class DiagnosisResultRepository implements PanacheRepositoryBase<DiagnosisResult, Integer> {
}
