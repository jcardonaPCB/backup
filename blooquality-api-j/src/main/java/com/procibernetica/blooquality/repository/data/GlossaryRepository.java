package com.procibernetica.blooquality.repository.data;

import com.procibernetica.blooquality.entity.data.Glossary;
import io.quarkus.hibernate.orm.panache.PanacheRepository;
import jakarta.enterprise.context.ApplicationScoped;

@ApplicationScoped
public class GlossaryRepository implements PanacheRepository<Glossary> {
}
