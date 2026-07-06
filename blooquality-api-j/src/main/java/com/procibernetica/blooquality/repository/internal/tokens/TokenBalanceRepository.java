package com.procibernetica.blooquality.repository.internal.tokens;

import com.procibernetica.blooquality.entity.tokens.TokenBalance;
import io.quarkus.hibernate.orm.panache.PanacheRepository;
import jakarta.enterprise.context.ApplicationScoped;

import java.util.Optional;

/**
 * Repository for {@link TokenBalance}.
 * Since each tenant has its own DB there is exactly one balance row per database.
 */
@ApplicationScoped
public class TokenBalanceRepository implements PanacheRepository<TokenBalance> {

    /** Returns the single balance row for this tenant's DB, if it exists. */
    public Optional<TokenBalance> findBalance() {
        return findAll().firstResultOptional();
    }
}
