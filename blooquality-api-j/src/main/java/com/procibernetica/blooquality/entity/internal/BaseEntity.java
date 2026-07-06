package com.procibernetica.blooquality.entity.internal;

import jakarta.persistence.*;
import lombok.AllArgsConstructor;
import lombok.NoArgsConstructor;
import lombok.experimental.SuperBuilder;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.SoftDelete;
import org.hibernate.annotations.UpdateTimestamp;

import java.time.Instant;

@MappedSuperclass
@AllArgsConstructor
@NoArgsConstructor
@SuperBuilder(toBuilder = true)
@SoftDelete
public abstract class BaseEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    public Long id;

    @CreationTimestamp
    @Column(nullable = false, updatable = false)
    public Instant createdAt;
    @UpdateTimestamp
    @Column(nullable = false)
    public Instant updatedAt;

    @Column
    Instant deletedAt;

    @PreRemove
    protected void beforeDelete(){
        this.deletedAt = Instant.now();
    }
}
