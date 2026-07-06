package com.procibernetica.blooquality.entity.internal.parameterization;

import jakarta.persistence.*;
import lombok.*;

import java.io.Serializable;
import java.util.UUID;

/*
 * Taken from the Node.js implementation:
 * Users should be a table, the thing is because we don't control the users it really doesn't matter
 * unless the app acquires a large amount of data to consider normalize this, drizzle seems to not like this scheme
 * with sql like queries
 */
@Entity
@Table(schema = "bq_internal")
@IdClass(SubsidiaryUsers.SubsidiaryUsersId.class)
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class SubsidiaryUsers {
    @Id
    @ManyToOne
    @JoinColumn(name = "subsidiary_id", nullable = false)
    public Subsidiary subsidiary;

    @Id
    @Column(name = "user_id", nullable = false)
    public UUID userId;
    @Column(nullable = false)
    public String username;

    @Data
    static class SubsidiaryUsersId implements Serializable {
        public Subsidiary subsidiary;
        public UUID userId;
    }
}
