package com.procibernetica.blooquality.repository.internal.parameterization;

import com.procibernetica.blooquality.entity.internal.parameterization.Source;
import io.quarkus.hibernate.orm.panache.PanacheRepository;
import io.quarkus.runtime.annotations.RegisterForReflection;
import jakarta.enterprise.context.ApplicationScoped;

import java.util.List;

@ApplicationScoped
public class SourceRepository implements PanacheRepository<Source> {

    // Because I am lazy
    @RegisterForReflection
    public record TableName(String sourceTable) {}

    public List<String> getActiveTables(){
        var res = findAll().project(TableName.class).list();
        return res.stream().map(e -> e.sourceTable).toList();
    }

}
