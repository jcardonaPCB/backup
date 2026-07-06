package com.procibernetica.blooquality.component.entitity;

import com.procibernetica.blooquality.dto.request.internal.extra.BlooUserRequest;
import com.procibernetica.blooquality.dto.request.internal.parameterization.SubsidiaryRequest;
import com.procibernetica.blooquality.entity.internal.parameterization.Subsidiary;
import com.procibernetica.blooquality.entity.internal.parameterization.SubsidiaryUsers;
import com.procibernetica.blooquality.repository.internal.parameterization.SubsidiaryRepository;
import com.procibernetica.blooquality.resources.PostgresResource;
import com.procibernetica.blooquality.service.internal.parameterization.SubsidiaryService;
import io.quarkus.hibernate.orm.panache.Panache;
import io.quarkus.test.TestTransaction;
import io.quarkus.test.common.QuarkusTestResource;
import io.quarkus.test.junit.QuarkusTest;
import io.quarkus.test.security.SecurityAttribute;
import io.quarkus.test.security.TestSecurity;
import jakarta.inject.Inject;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Objects;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

@QuarkusTest
@QuarkusTestResource(PostgresResource.class)
@TestSecurity(user = "11111111-1111-1111-1111-111111111111", roles = "admin",attributes = {@SecurityAttribute(key = "org", value = "testbloo")})
public class SubsidiaryServiceTest {

    @Inject
    SubsidiaryService subsidiaryService;

    @Inject
    SubsidiaryRepository subsidiaryRepository;

    @Test
    @TestTransaction
    void createSubsidiary(){
        var subsidiary = SubsidiaryRequest.builder()
                .contact("312546")
                .name("s1test")
                .nit("123456789")
                .users(List.of(
                        BlooUserRequest.builder()
                                .id(UUID.randomUUID())
                                .username("tester")
                                .build()
                )).build();

        this.subsidiaryService.createSubsidiary(subsidiary);
        var created = this.subsidiaryRepository.listAll().getFirst();
        assertNotNull(created.id);
        assertEquals("123456789", created.nit);
        assertEquals("tester", created.users.getFirst().username);
    }

    @Test
    @TestTransaction
    void deleteSubsidiary(){
        var subsidiary = Subsidiary.builder()
                .nit("123")
                .contact("cont")
                .name("sub1")
                .build();

        var u = SubsidiaryUsers.builder()
                .subsidiary(subsidiary)
                .userId(UUID.fromString("11111111-1111-1111-1111-111111111111"))
                .username("tester").build();
        subsidiary.users = List.of(u);
        this.subsidiaryRepository.persist(subsidiary);
        Panache.flush();


        this.subsidiaryService.deleteSubsidiary(subsidiary.id);
        assertEquals(0, this.subsidiaryRepository.count());
    }

    @Test
    @TestTransaction
    void editSubsidiary(){
        var subsidiary = Subsidiary.builder()
                .nit("123")
                .contact("cont")
                .name("sub1")
                .build();

        var u = SubsidiaryUsers.builder()
                .subsidiary(subsidiary)
                .userId(UUID.fromString("11111111-1111-1111-1111-111111111111"))
                .username("tester").build();
        subsidiary.users = List.of(u);
        this.subsidiaryRepository.persist(subsidiary);
        Panache.flush();

        var req = SubsidiaryRequest.builder()
                .contact("newcontact")
                .name("newsub")
                .nit("987654")
                .users(List.of(
                        BlooUserRequest.builder()
                                .id(UUID.randomUUID())
                                .username("tester")
                                .build()
                )).build();

        this.subsidiaryService.updateSubsidiary(req, subsidiary.id);
        var n = this.subsidiaryRepository.listAll().getFirst();
        assertEquals("newcontact", n.contact);
        assertEquals("newsub", n.name);
        assertEquals("987654", n.nit);
    }

    /**
     * Test the ability to delete users from subsidiaries and add new
     */
    @Test
    @TestTransaction
    void editSubsidiaryUsers(){
        var subsidiary = Subsidiary.builder()
                .nit("123")
                .contact("cont")
                .name("sub1")
                .build();

        var u = SubsidiaryUsers.builder()
                .subsidiary(subsidiary)
                .userId(UUID.fromString("11111111-1111-1111-1111-111111111111"))
                .username("tester").build();
        var u2 = SubsidiaryUsers.builder()
                .subsidiary(subsidiary)
                .userId(UUID.fromString("ee0e514c-d631-486a-94da-3adc7fca8ecb"))
                .username("otherold").build();
        subsidiary.users = List.of(u, u2);
        this.subsidiaryRepository.persist(subsidiary);
        Panache.flush();

        var req = SubsidiaryRequest.builder()
                .contact("cont")
                .name("sub1")
                .nit("123")
                .users(List.of(
                        BlooUserRequest.builder()
                                .id(UUID.fromString("11111111-1111-1111-1111-111111111111"))
                                .username("tester")
                                .build(),
                        BlooUserRequest.builder()
                                .id(UUID.fromString("7773c235-7fda-4c8c-bcfb-de4e0c12f420"))
                                .username("othernew")
                                .build()
                )).build();

        this.subsidiaryService.updateSubsidiary(req, subsidiary.id);
        var n = this.subsidiaryRepository.listAll().getFirst();
        assertFalse(n.users.stream().anyMatch(s -> Objects.equals(s.username, "otherold")));
        assertTrue(n.users.stream().anyMatch(s -> Objects.equals(s.username, "othernew")));
        assertTrue(n.users.stream().anyMatch(s -> Objects.equals(s.username, "tester")));
    }
}
