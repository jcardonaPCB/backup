package com.procibernetica.blooquality.component.rules;

import com.procibernetica.blooquality.dto.request.internal.rules.RuleTypeRequest;
import com.procibernetica.blooquality.entity.internal.parameterization.Subsidiary;
import com.procibernetica.blooquality.entity.internal.parameterization.SubsidiaryUsers;
import com.procibernetica.blooquality.repository.internal.parameterization.SubsidiaryRepository;
import com.procibernetica.blooquality.repository.internal.rules.RuleTypeRepository;
import com.procibernetica.blooquality.resources.PostgresResource;
import com.procibernetica.blooquality.service.internal.rules.RuleTypeService;
import io.quarkus.hibernate.orm.panache.Panache;
import io.quarkus.test.TestTransaction;
import io.quarkus.test.common.QuarkusTestResource;
import io.quarkus.test.junit.QuarkusTest;
import io.quarkus.test.security.SecurityAttribute;
import io.quarkus.test.security.TestSecurity;
import jakarta.inject.Inject;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

@QuarkusTest
@QuarkusTestResource(PostgresResource.class)
@TestSecurity(user = "11111111-1111-1111-1111-111111111111", roles = "admin",
        attributes = {@SecurityAttribute(key = "org", value = "testbloo")})
public class RuleTypeServiceTest {

    @Inject
    RuleTypeService ruleTypeService;

    @Inject
    RuleTypeRepository ruleTypeRepository;

    @Inject
    SubsidiaryRepository subsidiaryRepository;

    /** Creates a subsidiary so the session filter can resolve subsidiaries for the test user */
    private void seedSubsidiary() {
        var sub = Subsidiary.builder()
                .nit("111111111")
                .name("testSub")
                .contact("contact")
                .build();
        var user = SubsidiaryUsers.builder()
                .subsidiary(sub)
                .userId(UUID.fromString("11111111-1111-1111-1111-111111111111"))
                .username("testbloo")
                .build();
        sub.users = List.of(user);
        subsidiaryRepository.persist(sub);
        Panache.flush();
    }

    // Verifies that a new rule type is persisted with the correct name
    @Test
    @TestTransaction
    void createRuleType() {
        seedSubsidiary();
        var request = new RuleTypeRequest();
        request.name = "Completeness Rule";

        var response = ruleTypeService.createRuleType(request);

        assertNotNull(response.id);
        assertEquals("Completeness Rule", response.name);
        assertEquals(1, ruleTypeRepository.count());
    }

    // Verifies that the name of an existing rule type is updated correctly
    @Test
    @TestTransaction
    void updateRuleType() {
        seedSubsidiary();
        var createReq = new RuleTypeRequest();
        createReq.name = "OldName";
        var created = ruleTypeService.createRuleType(createReq);
        Panache.flush();

        var updateReq = new RuleTypeRequest();
        updateReq.name = "NewName";
        var updated = ruleTypeService.updateRuleType(updateReq, created.id);

        assertEquals("NewName", updated.name);
    }

    // Verifies that a rule type is removed from the database after deletion
    @Test
    @TestTransaction
    void deleteRuleType() {
        seedSubsidiary();
        var req = new RuleTypeRequest();
        req.name = "ToDelete";
        var created = ruleTypeService.createRuleType(req);
        Panache.flush();

        ruleTypeService.deleteRuleType(created.id);

        assertEquals(0, ruleTypeRepository.count());
    }
}

