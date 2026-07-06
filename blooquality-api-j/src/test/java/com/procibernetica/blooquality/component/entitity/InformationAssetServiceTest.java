package com.procibernetica.blooquality.component.entitity;
import com.procibernetica.blooquality.dto.request.internal.parameterization.InformationAssetRequest;
import com.procibernetica.blooquality.entity.internal.parameterization.*;
import com.procibernetica.blooquality.repository.internal.parameterization.*;
import com.procibernetica.blooquality.resources.PostgresResource;
import com.procibernetica.blooquality.service.internal.parameterization.InformationAssetService;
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
public class InformationAssetServiceTest {
    @Inject InformationAssetService informationAssetService;
    @Inject InformationAssetRepository informationAssetRepository;
    @Inject SubsidiaryRepository subsidiaryRepository;
    @Inject SourceRepository sourceRepository;
    private Subsidiary seedSubsidiary(String nit, String name) {
        var sub = Subsidiary.builder().nit(nit).name(name).contact("contact").build();
        var user = SubsidiaryUsers.builder()
                .subsidiary(sub)
                .userId(UUID.fromString("11111111-1111-1111-1111-111111111111"))
                .username("testbloo").build();
        sub.users = List.of(user);
        subsidiaryRepository.persist(sub);
        return sub;
    }
    private Source seedSource(Subsidiary sub, String name, String table) {
        var source = Source.builder().name(name).sourceTable(table).subsidiary(sub).build();
        sourceRepository.persist(source);
        return source;
    }
    private InformationAssetRequest buildRequest(String assetName, Long subsidiaryId, List<Long> sourceIds) {
        var req = new InformationAssetRequest();
        req.name = assetName;
        req.classificationType = InformationAssetClassificationType.HIGH;
        req.confidentiality = InformationAssetConfidentiality.MEDIUM;
        req.custodian = "custodian-test";
        req.integrity = InformationAssetIntegrity.LOW;
        req.dependency = "finance-area";
        req.format = InformationAssetFormat.POSTGRES;
        req.language = InformationAssetLanguage.SPANISH;
        req.updateFrequency = UpdateFrequency.DAILY;
        req.subsidiaryId = subsidiaryId;
        req.sourceIds = sourceIds;
        return req;
    }
    // Verifies that a new information asset is persisted with the correct name and linked sources
    @Test
    @TestTransaction
    void createInformationAsset() {
        var sub = seedSubsidiary("333333333", "iaSub");
        var src = seedSource(sub, "src_ia", "table_ia");
        Panache.flush();
        var response = informationAssetService.createIA(buildRequest("MyAsset", sub.id, List.of(src.id)));
        assertNotNull(response.id);
        assertEquals("MyAsset", response.name);
        assertEquals(1, informationAssetRepository.count());
    }
    // Verifies that updating an information asset changes its name
    @Test
    @TestTransaction
    void updateInformationAsset() {
        var sub = seedSubsidiary("444444444", "iaSub2");
        var src = seedSource(sub, "src_upd", "table_upd");
        Panache.flush();
        var created = informationAssetService.createIA(buildRequest("OriginalAsset", sub.id, List.of(src.id)));
        Panache.flush();
        var updated = informationAssetService.updateIA(buildRequest("UpdatedAsset", sub.id, List.of(src.id)), created.id);
        assertEquals("UpdatedAsset", updated.name);
    }
    // Verifies that the source list on an asset is replaced when updating
    @Test
    @TestTransaction
    void updateInformationAssetSources() {
        var sub = seedSubsidiary("555555555", "iaSub3");
        var src1 = seedSource(sub, "src_old", "table_old");
        var src2 = seedSource(sub, "src_new", "table_new");
        Panache.flush();
        var created = informationAssetService.createIA(buildRequest("AssetSrc", sub.id, List.of(src1.id)));
        Panache.flush();
        informationAssetService.updateIA(buildRequest("AssetSrc", sub.id, List.of(src2.id)), created.id);
        Panache.flush();
        var updated = informationAssetRepository.findById(created.id);
        assertTrue(updated.sources.stream().anyMatch(s -> s.id.equals(src2.id)));
        assertFalse(updated.sources.stream().anyMatch(s -> s.id.equals(src1.id)));
    }
    // Verifies that deleting an information asset removes it from the database
    @Test
    @TestTransaction
    void deleteInformationAsset() {
        var sub = seedSubsidiary("666666666", "iaSub4");
        var src = seedSource(sub, "src_del", "table_del");
        Panache.flush();
        var created = informationAssetService.createIA(buildRequest("ToDelete", sub.id, List.of(src.id)));
        Panache.flush();
        informationAssetService.deleteIA(created.id);
        assertEquals(0, informationAssetRepository.count());
    }
    // Verifies that deleting a non-existent information asset throws NotFoundException
    @Test
    @TestTransaction
    void deleteInformationAssetNotFound() {
        assertThrows(NotFoundException.class, () -> informationAssetService.deleteIA(9999L));
    }
}
