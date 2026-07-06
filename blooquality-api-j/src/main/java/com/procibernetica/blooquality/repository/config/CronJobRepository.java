package com.procibernetica.blooquality.repository.config;

import com.procibernetica.blooquality.entity.config.CronJob;
import io.quarkus.hibernate.orm.panache.PanacheRepository;
import jakarta.enterprise.context.ApplicationScoped;

@ApplicationScoped
public class CronJobRepository implements PanacheRepository<CronJob> {
}
