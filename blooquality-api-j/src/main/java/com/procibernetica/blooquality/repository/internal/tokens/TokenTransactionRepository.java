package com.procibernetica.blooquality.repository.internal.tokens;

import com.procibernetica.blooquality.entity.tokens.TokenTransaction;
import io.quarkus.hibernate.orm.panache.PanacheRepository;
import io.quarkus.panache.common.Sort;
import jakarta.enterprise.context.ApplicationScoped;

import java.util.List;

@ApplicationScoped
public class TokenTransactionRepository implements PanacheRepository<TokenTransaction> {

    /** Returns all transactions for this tenant's DB, most recent first. */
    public List<TokenTransaction> findAllByDate() {
        return listAll(Sort.descending("createdAt"));
    }
}
