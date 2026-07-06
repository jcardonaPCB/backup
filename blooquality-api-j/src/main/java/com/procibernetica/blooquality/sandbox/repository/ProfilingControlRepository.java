package com.procibernetica.blooquality.sandbox.repository;

import com.procibernetica.blooquality.sandbox.entity.ProfilingControl;
import io.quarkus.hibernate.orm.panache.PanacheRepositoryBase;
import jakarta.enterprise.context.ApplicationScoped;

import java.util.UUID;

@ApplicationScoped
public class ProfilingControlRepository implements PanacheRepositoryBase<ProfilingControl, UUID> {
}

