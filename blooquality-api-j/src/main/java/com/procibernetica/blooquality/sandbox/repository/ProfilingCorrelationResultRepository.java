package com.procibernetica.blooquality.sandbox.repository;
import com.procibernetica.blooquality.sandbox.entity.ProfilingCorrelationResult;
import com.procibernetica.blooquality.sandbox.entity.ProfilingCorrelationResultId;
import io.quarkus.hibernate.orm.panache.PanacheRepositoryBase;
import jakarta.enterprise.context.ApplicationScoped;
@ApplicationScoped
public class ProfilingCorrelationResultRepository implements PanacheRepositoryBase<ProfilingCorrelationResult, ProfilingCorrelationResultId> {
}
