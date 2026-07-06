package com.procibernetica.blooquality.component.entitity;

import com.procibernetica.blooquality.dto.request.internal.parameterization.SourceRequest;
import com.procibernetica.blooquality.entity.internal.parameterization.Source;
import com.procibernetica.blooquality.entity.internal.parameterization.Subsidiary;
import com.procibernetica.blooquality.entity.internal.parameterization.SubsidiaryUsers;
import com.procibernetica.blooquality.repository.internal.parameterization.SourceRepository;
import com.procibernetica.blooquality.repository.internal.parameterization.SubsidiaryRepository;
import com.procibernetica.blooquality.resources.PostgresResource;
import com.procibernetica.blooquality.service.internal.parameterization.SourceService;
import io.quarkus.hibernate.orm.panache.Panache;
import io.quarkus.test.TestTransaction;
import io.quarkus.test.common.QuarkusTestResource;
import io.quarkus.test.junit.QuarkusTest;
import io.quarkus.test.security.SecurityAttribute;
import io.quarkus.test.security.TestSecurity;
import jakarta.inject.Inject;
import jakarta.ws.rs.NotFoundException;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

@QuarkusTest
@QuarkusTestResource(PostgresResource.class)
@TestSecurity(user = "11111111-1111-1111-1111-111111111111", roles = {"admin", "user"},
        attributes = {@SecurityAttribute(key = "org", value = "testbloo")})
public class SourceServiceTest {

    @Inject
    SourceService sourceService;

    @Inject
    SourceRepository sourceRepository;

    @Inject
    SubsidiaryRepository subsidiaryRepository;

    /** Seeds and returns a persisted subsidiary + source */
    private Source seedSource() {
        var sub = Subsidiary.builder()
                .nit("222222222")
                .name("srcSub")
                .contact("contact")
                .build();
        var user = SubsidiaryUsers.builder()
                .subsidiary(sub)
                .userId(UUID.fromString("11111111-1111-1111-1111-111111111111"))
                .username("testbloo")
                .build();
        sub.users = List.of(user);
        subsidiaryRepository.persist(sub);

        var source = Source.builder()
                .name("mySource")
                .sourceTable("my_table")
                .subsidiary(sub)
                .build();
        sourceRepository.persist(source);
        Panache.flush();
        return source;
    }

    // Verifies that an existing source has its name updated correctly
    @Test
    @TestTransaction
    void updateSourceName() {
        var source = seedSource();

        var request = new SourceRequest();
        request.name = "updatedSource";
        request.sourceTable = source.sourceTable;

        var response = sourceService.updateSource(request, source.id);

        assertEquals("updatedSource", response.name);
    }

    // Verifies that updating a non-existent source throws NotFoundException
    @Test
    @TestTransaction
    void updateSourceNotFound() {
        seedSource();
        var request = new SourceRequest();
        request.name = "ghost";
        request.sourceTable = "ghost_table";

        assertThrows(NotFoundException.class, () -> sourceService.updateSource(request, 9999L));
    }

    // Verifies that deleting an existing source removes it from the database
    @Test
    @TestTransaction
    void deleteSource() {
        var source = seedSource();

        sourceService.deleteSource(source.id);

        assertEquals(0, sourceRepository.count());
    }

    // Verifies that fetching a non-existent source throws NotFoundException
    @Test
    @TestTransaction
    void getSourceNotFound() {
        assertThrows(NotFoundException.class, () -> sourceService.getSource(9999L));
    }
}

