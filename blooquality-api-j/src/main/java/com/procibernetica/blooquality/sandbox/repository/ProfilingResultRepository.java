package com.procibernetica.blooquality.sandbox.repository;

import com.procibernetica.blooquality.sandbox.entity.ProfilingResult;
import com.procibernetica.blooquality.sandbox.entity.ProfilingResultId;
import io.quarkus.hibernate.orm.panache.PanacheRepositoryBase;
import jakarta.enterprise.context.ApplicationScoped;

@ApplicationScoped
public class ProfilingResultRepository implements PanacheRepositoryBase<ProfilingResult, ProfilingResultId> {
}

