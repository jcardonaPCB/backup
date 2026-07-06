package com.procibernetica.blooquality.component.remediation;
import com.procibernetica.blooquality.dto.request.internal.remediation.FixPlanRequest;
import com.procibernetica.blooquality.entity.internal.diagnosis.FindingStatus;
import com.procibernetica.blooquality.entity.internal.parameterization.*;
import com.procibernetica.blooquality.entity.internal.remediation.*;
import com.procibernetica.blooquality.entity.internal.rule.*;
import com.procibernetica.blooquality.repository.internal.diagnosis.FindingRepository;
import com.procibernetica.blooquality.repository.internal.parameterization.*;
import com.procibernetica.blooquality.repository.internal.remediation.FixPlanRepository;
import com.procibernetica.blooquality.repository.internal.rules.RuleRepository;
import com.procibernetica.blooquality.resources.PostgresResource;
import com.procibernetica.blooquality.service.internal.remediation.FixPlanService;
import io.quarkus.hibernate.orm.panache.Panache;
import io.quarkus.test.TestTransaction;
import io.quarkus.test.common.QuarkusTestResource;
import io.quarkus.test.junit.QuarkusTest;
import io.quarkus.test.security.SecurityAttribute;
import io.quarkus.test.security.TestSecurity;
import jakarta.inject.Inject;
import jakarta.ws.rs.BadRequestException;
import jakarta.ws.rs.NotFoundException;
import org.junit.jupiter.api.Test;
import java.time.LocalDate;
import java.util.HashSet;
import java.util.List;
import java.util.UUID;
import static org.junit.jupiter.api.Assertions.*;
@QuarkusTest
@QuarkusTestResource(PostgresResource.class)
@TestSecurity(user = "11111111-1111-1111-1111-111111111111", roles = {"admin", "user"},
        attributes = {@SecurityAttribute(key = "org", value = "testbloo")})
public class FixPlanServiceTest {
    @Inject FixPlanService fixPlanService;
    @Inject FixPlanRepository fixPlanRepository;
    @Inject SubsidiaryRepository subsidiaryRepository;
    @Inject SourceRepository sourceRepository;
    @Inject SourceFieldRepository sourceFieldRepository;
    @Inject InformationAssetRepository informationAssetRepository;
    @Inject FindingRepository findingRepository;
    @Inject RuleRepository ruleRepository;
    record SeedResult(Long findingId, Long ruleId) {}
    /** Seeds subsidiary, source, source field, rule, information asset, and finding */
    private SeedResult seedAll(String suffix) {
        var sub = Subsidiary.builder().nit("88" + suffix).name("sub" + suffix).contact("c").build();
        var user = SubsidiaryUsers.builder()
                .subsidiary(sub)
                .userId(UUID.fromString("11111111-1111-1111-1111-111111111111"))
                .username("testbloo").build();
        sub.users = List.of(user);
        subsidiaryRepository.persist(sub);
        var src = Source.builder().name("src" + suffix).sourceTable("tbl" + suffix).subsidiary(sub).build();
        sourceRepository.persist(src);
        var sf = SourceField.builder().name("col" + suffix).internalType("integer").source(src).build();
        sourceFieldRepository.persist(sf);
        var rule = FieldRule.builder()
                .name("rule" + suffix)
                .expression("_FIELD_ > 0")
                .dimension(RuleDimension.COMPLETENESS)
                .type(RuleTypeEnum.REMEDIATION)
                .status(RuleStatus.ACTIVE)
                .sourceFields(new HashSet<>())
                .build();
        ruleRepository.persist(rule);
        var ia = new InformationAsset();
        ia.name = "ia" + suffix;
        ia.classificationType = InformationAssetClassificationType.HIGH;
        ia.confidentiality = InformationAssetConfidentiality.MEDIUM;
        ia.custodian = "cust";
        ia.integrity = InformationAssetIntegrity.LOW;
        ia.dependency = "dep";
        ia.format = InformationAssetFormat.POSTGRES;
        ia.language = InformationAssetLanguage.SPANISH;
        ia.updateFrequency = UpdateFrequency.DAILY;
        ia.subsidiary = sub;
        ia.sources = new HashSet<>(List.of(src));
        informationAssetRepository.persist(ia);
        var finding = new com.procibernetica.blooquality.entity.internal.diagnosis.Finding();
        finding.name = "finding" + suffix;
        finding.description = "desc";
        finding.analysis = "analysis";
        finding.date = LocalDate.now();
        finding.status = FindingStatus.ACTIVE;
        finding.informationAsset = ia;
        finding.rule = rule;
        finding.sourceField = sf;
        findingRepository.persist(finding);
        Panache.flush();
        return new SeedResult(finding.id, rule.id);
    }
    private FixPlanRequest buildRequest(SeedResult seed) {
        var req = new FixPlanRequest();
        req.actionType = FixPlanActionType.FIX;
        req.qualityManager = "manager1";
        req.priority = FixPlanPriority.HIGH;
        req.findingId = seed.findingId();
        req.fixRuleId = seed.ruleId();
        req.comments = "test comment";
        return req;
    }
    // Verifies that a new fix plan is created and linked to the correct finding and rule
    @Test
    @TestTransaction
    void createFixPlan() {
        var seed = seedAll("1");
        var response = fixPlanService.createFixPlan(buildRequest(seed));
        assertNotNull(response.id);
        assertEquals(FixPlanStatus.ANALYSIS, response.status);
        assertEquals(1, fixPlanRepository.count());
    }
    // Verifies that the fix plan status advances from ANALYSIS to DEVELOPMENT
    @Test
    @TestTransaction
    void advancePlanFromAnalysisToDevelopment() {
        var seed = seedAll("2");
        var created = fixPlanService.createFixPlan(buildRequest(seed));
        Panache.flush();
        var advanced = fixPlanService.advancePlan(created.id);
        assertEquals(FixPlanStatus.DEVELOPMENT, advanced.status);
    }
    // Verifies that the fix plan advances through all stages up to CLOSING
    @Test
    @TestTransaction
    void advancePlanThroughAllStages() {
        var seed = seedAll("3");
        var created = fixPlanService.createFixPlan(buildRequest(seed));
        Panache.flush();
        fixPlanService.advancePlan(created.id); // DEVELOPMENT
        fixPlanService.advancePlan(created.id); // TESTING
        fixPlanService.advancePlan(created.id); // DEPLOYMENT
        var closing = fixPlanService.advancePlan(created.id); // CLOSING
        assertEquals(FixPlanStatus.CLOSING, closing.status);
    }
    // Verifies that advancing a CLOSING fix plan throws BadRequestException
    @Test
    @TestTransaction
    void advancePlanAlreadyClosedThrows() {
        var seed = seedAll("4");
        var created = fixPlanService.createFixPlan(buildRequest(seed));
        Panache.flush();
        fixPlanService.advancePlan(created.id); // -> DEVELOPMENT
        fixPlanService.advancePlan(created.id); // -> TESTING
        fixPlanService.advancePlan(created.id); // -> DEPLOYMENT
        fixPlanService.advancePlan(created.id); // -> CLOSING
        assertThrows(BadRequestException.class, () -> fixPlanService.advancePlan(created.id));
    }
    // Verifies that deleting a fix plan removes it from the database
    @Test
    @TestTransaction
    void deleteFixPlan() {
        var seed = seedAll("5");
        var created = fixPlanService.createFixPlan(buildRequest(seed));
        Panache.flush();
        fixPlanService.deleteFixPlan(created.id);
        assertEquals(0, fixPlanRepository.count());
    }
    // Verifies that fetching a non-existent fix plan throws NotFoundException
    @Test
    @TestTransaction
    void getFixPlanNotFound() {
        assertThrows(NotFoundException.class, () -> fixPlanService.getFixPlan(9999L));
    }
}
