package com.procibernetica.blooquality.component;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.procibernetica.blooquality.dto.notebooks.NotebookConfig;
import com.procibernetica.blooquality.dto.request.process.JobRequest;
import com.procibernetica.blooquality.entity.internal.JobType;
import com.procibernetica.blooquality.entity.internal.parameterization.Source;
import com.procibernetica.blooquality.entity.internal.parameterization.SourceField;
import com.procibernetica.blooquality.entity.internal.parameterization.Subsidiary;
import com.procibernetica.blooquality.entity.internal.rule.*;
import com.procibernetica.blooquality.repository.internal.parameterization.SourceFieldRepository;
import com.procibernetica.blooquality.repository.internal.parameterization.SourceRepository;
import com.procibernetica.blooquality.repository.internal.parameterization.SubsidiaryRepository;
import com.procibernetica.blooquality.repository.internal.rules.RuleRepository;
import com.procibernetica.blooquality.service.process.DiagRemService;
import io.quarkus.hibernate.orm.panache.Panache;
import io.quarkus.test.TestTransaction;
import io.quarkus.test.common.QuarkusTestResource;
import io.quarkus.test.junit.QuarkusTest;
import io.quarkus.test.security.SecurityAttribute;
import io.quarkus.test.security.TestSecurity;
import jakarta.inject.Inject;
import org.junit.jupiter.api.Test;
import com.procibernetica.blooquality.resources.PostgresResource;

import java.util.HashSet;
import java.util.LinkedList;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;

@QuarkusTest
@QuarkusTestResource(PostgresResource.class)
@TestSecurity(user = "11111111-1111-1111-1111-111111111111", roles = {"admin", "user"},
        attributes = {@SecurityAttribute(key = "org", value = "testbloo")})
public class DiagRemServiceTest {
    @Inject
    DiagRemService diagRemService;

    @Inject
    SourceRepository sourceRepository;

    @Inject
    RuleRepository ruleRepository;

    @Inject
    SourceFieldRepository sourceFieldRepository;

    @Inject
    SubsidiaryRepository subsidiaryRepository;

    @Inject
    ObjectMapper objectMapper;
    @Test
    @TestTransaction
    void checkRemConfig() throws JsonProcessingException {
        var sub = Subsidiary.builder()
                .nit("123456789")
                .name("testSub")
                .contact("contactTest")
                .build();
        this.subsidiaryRepository.persist(sub);
        var s1 = Source.builder()
                .name("source1")
                .sourceTable("test")
                .subsidiary(sub)
                .build();
        this.sourceRepository.persist(s1);
        var r1 = FieldRule.builder()
                .name("Rule 1 test")
                .type(RuleTypeEnum.DIAGNOSIS)
                .dimension(RuleDimension.COMPLETENESS) // worthless
                .expression("_FIELD_ > 5")
                .status(RuleStatus.ACTIVE)
                .sourceFields(new HashSet<>())
                .build();

        var r2 = FieldRule.builder()
                .name("Rule 2 test")
                .type(RuleTypeEnum.DIAGNOSIS)
                .dimension(RuleDimension.COMPLETENESS) // worthless
                .expression("_FIELD_ = 5")
                .status(RuleStatus.ACTIVE)
                .sourceFields(new HashSet<>())
                .build();

        var r3 = FieldRule.builder()
                .name("Rule 1 rem")
                .type(RuleTypeEnum.REMEDIATION)
                .dimension(RuleDimension.COMPLETENESS) // worthless
                .expression("_FIELD_ + 5")
                .status(RuleStatus.ACTIVE)
                .sourceFields(new HashSet<>())
                .build();

        var r4 = FieldRule.builder()
                .name("Rule 2 rem")
                .type(RuleTypeEnum.REMEDIATION)
                .dimension(RuleDimension.COMPLETENESS) // worthless
                .expression("_FIELD_ - 5")
                .status(RuleStatus.ACTIVE)
                .sourceFields(new HashSet<>())
                .build();

        this.ruleRepository.persist(List.of(r1,r2,r3,r4));

        var sf = List.of(
                SourceField.builder()
                        .name("x")
                        .internalType("test")
                        .rules(List.of(r1, r3))
                        .source(s1)
                        .build(),
                SourceField.builder()
                        .name("y")
                        .internalType("test")
                        .rules(List.of(r1, r3))
                        .source(s1)
                        .build(),
                SourceField.builder()
                        .name("z")
                        .internalType("test")
                        .rules(List.of(r1, r3))
                        .source(s1)
                        .build(),

                SourceField.builder()
                        .name("name")
                        .internalType("test")
                        .rules(List.of(r2, r4))
                        .source(s1)
                        .build(),
                SourceField.builder()
                        .name("age")
                        .internalType("test")
                        .rules(List.of(r1, r2, r3, r4))
                        .source(s1)
                        .build(),

                SourceField.builder()
                        .name("email")
                        .internalType("test")
                        .rules(List.of(r1, r3, r4))
                        .source(s1)
                        .build(),
                SourceField.builder()
                        .name("forgotten")
                        .internalType("test")
                        .rules(new LinkedList<>())
                        .source(s1)
                        .build()
        );
        this.sourceFieldRepository.persist(sf);
        sf.forEach(e -> e.rules.forEach(s -> s.sourceFields.add(e)));
        s1.sourceFields = sf;
        this.sourceRepository.persist(s1);
        Panache.getEntityManager().flush();
        // ACTUAL TEST
        var r = new JobRequest();
        r.sourceId = s1.id;
        var config = this.diagRemService.genJobConfig(JobType.REMEDIATION, r);
        System.out.println(this.objectMapper.writeValueAsString(config));
        assertEquals(Stream.of(r1,r2,r3,r4).map(s -> s.id).collect(Collectors.toSet()), config.rules.stream().map(NotebookConfig.RuleConfig::id).collect(Collectors.toSet()));
        assertEquals(sf.stream().map(s -> s.name).collect(Collectors.toSet()), config.sources.getFirst().fields().stream().map(NotebookConfig.FieldConfig::name).collect(Collectors.toSet()));
        assertEquals(s1.sourceTable, config.sources.getFirst().sourceTable());
        assertEquals(0, config.sources.getFirst().rules().size());

    }

    @Test
    @TestTransaction
    void checkConfig2() throws JsonProcessingException {
        var sub = Subsidiary.builder()
                .nit("123456789")
                .name("testSub")
                .contact("contactTest")
                .build();
        this.subsidiaryRepository.persist(sub);
        var s1 = Source.builder()
                .name("source1")
                .sourceTable("test")
                .subsidiary(sub)
                .build();
        this.sourceRepository.persist(s1);
        var r1 = FieldRule.builder()
                .name("Rule 1 test")
                .type(RuleTypeEnum.DIAGNOSIS)
                .dimension(RuleDimension.COMPLETENESS) // worthless
                .expression("_FIELD_ > 5")
                .status(RuleStatus.ACTIVE)
                .sourceFields(new HashSet<>())
                .build();

        var r2 = FieldRule.builder()
                .name("Rule 2 test")
                .type(RuleTypeEnum.DIAGNOSIS)
                .dimension(RuleDimension.COMPLETENESS) // worthless
                .expression("_FIELD_ = 5")
                .status(RuleStatus.ACTIVE)
                .sourceFields(new HashSet<>())
                .build();

        var r3 = FieldRule.builder()
                .name("Rule 1 rem")
                .type(RuleTypeEnum.REMEDIATION)
                .dimension(RuleDimension.COMPLETENESS) // worthless
                .expression("_FIELD_ + 5")
                .status(RuleStatus.ACTIVE)
                .sourceFields(new HashSet<>())
                .build();

        var r4 = PythonFunRule.builder()
                .name("Rule 2 rem from python")
                .type(RuleTypeEnum.REMEDIATION)
                .dimension(RuleDimension.COMPLETENESS) // worthless
                .expression("call_python_fun")
                .status(RuleStatus.ACTIVE)
                .sourceFields(new HashSet<>())
                .build();

        this.ruleRepository.persist(List.of(r1,r2,r3,r4));

        var sf = List.of(
                SourceField.builder()
                        .name("x")
                        .internalType("test")
                        .rules(List.of(r1, r3))
                        .source(s1)
                        .build(),
                SourceField.builder()
                        .name("y")
                        .internalType("test")
                        .rules(List.of(r1, r3))
                        .source(s1)
                        .build(),
                SourceField.builder()
                        .name("z")
                        .internalType("test")
                        .rules(List.of(r1, r3))
                        .source(s1)
                        .build(),

                SourceField.builder()
                        .name("name")
                        .internalType("test")
                        .rules(List.of(r2))
                        .pythonFunRule(List.of(r4))
                        .source(s1)
                        .build(),
                SourceField.builder()
                        .name("age")
                        .internalType("test")
                        .rules(List.of(r1, r2, r3))
                        .pythonFunRule(List.of(r4))
                        .source(s1)
                        .build(),

                SourceField.builder()
                        .name("email")
                        .internalType("test")
                        .rules(List.of(r1, r3))
                        .pythonFunRule(List.of(r4))
                        .source(s1)
                        .build(),
                SourceField.builder()
                        .name("forgotten")
                        .internalType("test")
                        .rules(new LinkedList<>())
                        .source(s1)
                        .build()
        );
        this.sourceFieldRepository.persist(sf);
        sf.forEach(e -> e.rules.forEach(s -> s.sourceFields.add(e)));
        s1.sourceFields = sf;
        this.sourceRepository.persist(s1);
        Panache.getEntityManager().flush();
        // ACTUAL TEST
        var r = new JobRequest();
        r.sourceId = s1.id;
        var config = this.diagRemService.genJobConfig(JobType.REMEDIATION, r);
        System.out.println(this.objectMapper.writeValueAsString(config));
        assertEquals(Stream.of(r1,r2,r3,r4).map(s -> s.id).collect(Collectors.toSet()), config.rules.stream().map(NotebookConfig.RuleConfig::id).collect(Collectors.toSet()));
        assertEquals(sf.stream().map(s -> s.name).collect(Collectors.toSet()), config.sources.getFirst().fields().stream().map(NotebookConfig.FieldConfig::name).collect(Collectors.toSet()));
        assertEquals(s1.sourceTable, config.sources.getFirst().sourceTable());
        assertEquals(0, config.sources.getFirst().rules().size());

    }

}
