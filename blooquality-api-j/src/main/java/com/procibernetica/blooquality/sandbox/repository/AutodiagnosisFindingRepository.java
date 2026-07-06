package com.procibernetica.blooquality.sandbox.repository;
import com.procibernetica.blooquality.sandbox.entity.AutodiagnosisFinding;
import io.quarkus.hibernate.orm.panache.PanacheRepositoryBase;
import jakarta.enterprise.context.ApplicationScoped;
@ApplicationScoped
public class AutodiagnosisFindingRepository implements PanacheRepositoryBase<AutodiagnosisFinding, Long> {
}
