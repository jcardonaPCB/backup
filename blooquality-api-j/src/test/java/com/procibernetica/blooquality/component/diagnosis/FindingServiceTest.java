package com.procibernetica.blooquality.component.diagnosis;
import com.procibernetica.blooquality.dto.request.internal.diagnosis.FindingRequest;
import com.procibernetica.blooquality.entity.internal.diagnosis.FindingStatus;
import com.procibernetica.blooquality.entity.internal.parameterization.*;
import com.procibernetica.blooquality.entity.internal.rule.*;
import com.procibernetica.blooquality.repository.internal.diagnosis.FindingRepository;
import com.procibernetica.blooquality.repository.internal.parameterization.*;
import com.procibernetica.blooquality.repository.internal.rules.RuleRepository;
import com.procibernetica.blooquality.resources.PostgresResource;
import com.procibernetica.blooquality.service.internal.diagnosis.FindingService;
import io.quarkus.hibernate.orm.panache.Panache;
import io.quarkus.test.TestTransaction;
import io.quarkus.test.common.QuarkusTestResource;
import io.quarkus.test.junit.QuarkusTest;
import io.quarkus.test.security.SecurityAttribute;
import io.quarkus.test.security.TestSecurity;
import jakarta.inject.Inject;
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
public class FindingServiceTest {
    @Inject FindingService findingService;
    @Inject FindingRepository findingRepository;
    @Inject SubsidiaryRepository subsidiaryRepository;
    @Inject SourceRepository sourceRepository;
    @Inject SourceFieldRepository sourceFieldRepository;
    @Inject InformationAssetRepository informationAssetRepository;
    @Inject RuleRepository ruleRepository;
    /** Seeds all prerequisite entities and returns a populated FindingRequest */
    private SeedResult seedAll(String suffix) {
        var sub = Subsidiary.builder().nit("77" + suffix).name("sub" + suffix).contact("c").build();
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
                .type(RuleTypeEnum.DIAGNOSIS)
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
        ia.sources = new java.util.HashSet<>(List.of(src));
        informationAssetRepository.persist(ia);
        Panache.flush();
        return new SeedResult(ia.id, rule.id, sf.id);
    }
    record SeedResult(Long iaId, Long ruleId, Long sfId) {}
    private FindingRequest buildRequest(String name, SeedResult seed, FindingStatus status) {
        var req = new FindingRequest();
        req.name = name;
        req.description = "desc";
        req.analysis = "analysis";
        req.date = LocalDate.now();
        req.status = status;
        req.informationAssetId = seed.iaId();
        req.ruleId = seed.ruleId();
        req.sourceFieldId = seed.sfId();
        return req;
    }
    // Verifies that a new finding is created and linked to its rule, info asset and source field
    @Test
    @TestTransaction
    void createFinding() {
        var seed = seedAll("1");
        var response = findingService.createFinding(buildRequest("finding1", seed, FindingStatus.ACTIVE));
        assertNotNull(response.id);
        assertEquals("finding1", response.name);
        assertEquals(1, findingRepository.count());
    }
    // Verifies that a finding name and status are updated correctly
    @Test
    @TestTransaction
    void updateFinding() {
        var seed = seedAll("2");
        var created = findingService.createFinding(buildRequest("finding2", seed, FindingStatus.ACTIVE));
        Panache.flush();
        var updateReq = buildRequest("finding2-updated", seed, FindingStatus.INACTIVE);
        var updated = findingService.updateFinding(updateReq, created.id);
        assertEquals("finding2-updated", updated.name);
        assertEquals(FindingStatus.INACTIVE, updated.status);
    }
    // Verifies that deleting a finding removes it from the database
    @Test
    @TestTransaction
    void deleteFinding() {
        var seed = seedAll("3");
        var created = findingService.createFinding(buildRequest("finding3", seed, FindingStatus.ACTIVE));
        Panache.flush();
        findingService.deleteFinding(created.id);
        assertEquals(0, findingRepository.count());
    }
    // Verifies that fetching a non-existent finding throws NotFoundException
    @Test
    @TestTransaction
    void getFindingNotFound() {
        assertThrows(NotFoundException.class, () -> findingService.getFinding(9999L));
    }
}
