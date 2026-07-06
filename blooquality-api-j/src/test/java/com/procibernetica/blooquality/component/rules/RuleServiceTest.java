package com.procibernetica.blooquality.component.rules;

import com.procibernetica.blooquality.dto.request.internal.rules.FieldRuleRequest;
import com.procibernetica.blooquality.dto.request.internal.rules.PythonFunRuleRequest;
import com.procibernetica.blooquality.entity.internal.parameterization.Source;
import com.procibernetica.blooquality.entity.internal.parameterization.SourceField;
import com.procibernetica.blooquality.entity.internal.parameterization.Subsidiary;
import com.procibernetica.blooquality.entity.internal.parameterization.SubsidiaryUsers;
import com.procibernetica.blooquality.entity.internal.rule.RuleApplicationType;
import com.procibernetica.blooquality.entity.internal.rule.RuleDimension;
import com.procibernetica.blooquality.entity.internal.rule.RuleStatus;
import com.procibernetica.blooquality.entity.internal.rule.RuleTypeEnum;
import com.procibernetica.blooquality.repository.internal.parameterization.SourceFieldRepository;
import com.procibernetica.blooquality.repository.internal.parameterization.SourceRepository;
import com.procibernetica.blooquality.repository.internal.parameterization.SubsidiaryRepository;
import com.procibernetica.blooquality.repository.internal.rules.RuleRepository;
import com.procibernetica.blooquality.resources.PostgresResource;
import com.procibernetica.blooquality.service.internal.rules.RuleService;
import io.quarkus.hibernate.orm.panache.Panache;
import io.quarkus.test.TestTransaction;
import io.quarkus.test.common.QuarkusTestResource;
import io.quarkus.test.junit.QuarkusTest;
import io.quarkus.test.security.SecurityAttribute;
import io.quarkus.test.security.TestSecurity;
import jakarta.inject.Inject;
import org.junit.jupiter.api.Test;

import java.util.HashSet;
import java.util.LinkedList;
import java.util.List;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

@QuarkusTest
@QuarkusTestResource(PostgresResource.class)
@TestSecurity(user = "11111111-1111-1111-1111-111111111111", roles = {"admin", "user"},
        attributes = {@SecurityAttribute(key = "org", value = "testbloo")})
public class RuleServiceTest {

    @Inject
    RuleService ruleService;

    @Inject
    RuleRepository ruleRepository;

    @Inject
    SubsidiaryRepository subsidiaryRepository;

    @Inject
    SourceRepository sourceRepository;

    @Inject
    SourceFieldRepository sourceFieldRepository;

    /** Seeds a subsidiary, source, and source fields returning the persisted source fields */
    private List<SourceField> seedData() {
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

        var source = Source.builder()
                .name("src1")
                .sourceTable("table1")
                .subsidiary(sub)
                .build();
        sourceRepository.persist(source);

        var sf1 = SourceField.builder().name("col1").internalType("integer").source(source).build();
        var sf2 = SourceField.builder().name("col2").internalType("varchar").source(source).build();
        sourceFieldRepository.persist(List.of(sf1, sf2));
        Panache.flush();
        return List.of(sf1, sf2);
    }

    // Verifies that a FIELD rule is created and linked to the given source fields
    @Test
    @TestTransaction
    void createFieldRule() {
        var fields = seedData();

        var request = new FieldRuleRequest();
        request.name = "field_rule_1";
        request.expression = "_FIELD_ > 0";
        request.dimension = RuleDimension.COMPLETENESS;
        request.type = RuleTypeEnum.DIAGNOSIS;
        request.status = RuleStatus.ACTIVE;
        request.applicationType = RuleApplicationType.FIELD;
        request.sourceFieldIds = fields.stream().map(f -> f.id).toList();

        var response = ruleService.createRule(request);

        assertNotNull(response.id);
        assertEquals("field_rule_1", response.name);
        assertEquals(1, ruleRepository.count());
    }

    // Verifies that a PYTHON_FUN rule is persisted with the correct expression
    @Test
    @TestTransaction
    void createPythonFunRule() {
        var fields = seedData();

        var request = new PythonFunRuleRequest();
        request.name = "python_rule_1";
        request.expression = "call_python_fun";
        request.dimension = RuleDimension.COMPLETENESS;
        request.type = RuleTypeEnum.REMEDIATION;
        request.status = RuleStatus.ACTIVE;
        request.applicationType = RuleApplicationType.PYTHON_FUN;
        request.sourceFieldIds = fields.stream().map(f -> f.id).toList();

        var response = ruleService.createRule(request);

        assertNotNull(response.id);
        assertEquals("call_python_fun", response.expression);
    }

    // Verifies that updating a rule changes its name and expression
    @Test
    @TestTransaction
    void updateFieldRule() {
        var fields = seedData();

        var createReq = new FieldRuleRequest();
        createReq.name = "rule_to_update";
        createReq.expression = "_FIELD_ > 0";
        createReq.dimension = RuleDimension.COMPLETENESS;
        createReq.type = RuleTypeEnum.DIAGNOSIS;
        createReq.status = RuleStatus.ACTIVE;
        createReq.applicationType = RuleApplicationType.FIELD;
        createReq.sourceFieldIds = fields.stream().map(f -> f.id).toList();
        var created = ruleService.createRule(createReq);
        Panache.flush();

        var updateReq = new FieldRuleRequest();
        updateReq.name = "rule_updated";
        updateReq.expression = "_FIELD_ < 100";
        updateReq.dimension = RuleDimension.COMPLETENESS;
        updateReq.type = RuleTypeEnum.DIAGNOSIS;
        updateReq.status = RuleStatus.ACTIVE;
        updateReq.applicationType = RuleApplicationType.FIELD;
        updateReq.sourceFieldIds = List.of(fields.getFirst().id);
        var updated = ruleService.updateRule(updateReq, created.id);

        assertEquals("rule_updated", updated.name);
        assertEquals("_FIELD_ < 100", updated.expression);
    }

    // Verifies that deleting a rule removes it from the database
    @Test
    @TestTransaction
    void deleteRule() {
        var fields = seedData();

        var request = new FieldRuleRequest();
        request.name = "rule_to_delete";
        request.expression = "_FIELD_ != null";
        request.dimension = RuleDimension.COMPLETENESS;
        request.type = RuleTypeEnum.DIAGNOSIS;
        request.status = RuleStatus.ACTIVE;
        request.applicationType = RuleApplicationType.FIELD;
        request.sourceFieldIds = fields.stream().map(f -> f.id).toList();
        var created = ruleService.createRule(request);
        Panache.flush();

        ruleService.deleteRule(created.id);

        assertEquals(0, ruleRepository.count());
    }

    // Verifies that a rule status is updated in bulk via setBatchStatus
    @Test
    @TestTransaction
    void setRuleStatusInactive() {
        var fields = seedData();

        var request = new FieldRuleRequest();
        request.name = "rule_batch";
        request.expression = "_FIELD_ > 0";
        request.dimension = RuleDimension.COMPLETENESS;
        request.type = RuleTypeEnum.DIAGNOSIS;
        request.status = RuleStatus.ACTIVE;
        request.applicationType = RuleApplicationType.FIELD;
        request.sourceFieldIds = fields.stream().map(f -> f.id).toList();
        ruleService.createRule(request);
        Panache.flush();

        var rule = ruleRepository.listAll().getFirst();
        var statusReq = new com.procibernetica.blooquality.dto.request.internal.rules.RuleSetStatusRequest();
        statusReq.ruleIds = List.of(rule.id);
        statusReq.status = RuleStatus.INACTIVE;
        ruleService.setBatchStatus(statusReq);
        Panache.flush();

        assertEquals(RuleStatus.INACTIVE, ruleRepository.findById(rule.id).status);
    }
}

