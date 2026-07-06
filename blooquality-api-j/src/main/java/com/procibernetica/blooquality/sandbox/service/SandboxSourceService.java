package com.procibernetica.blooquality.sandbox.service;

import com.procibernetica.blooquality.sandbox.config.SandboxConfig;
import com.procibernetica.blooquality.entity.internal.parameterization.Source;
import com.procibernetica.blooquality.entity.internal.parameterization.SourceField;
import com.procibernetica.blooquality.entity.internal.parameterization.Subsidiary;
import com.procibernetica.blooquality.exception.ApiException;
import com.procibernetica.blooquality.repository.internal.parameterization.SourceRepository;
import com.procibernetica.blooquality.repository.internal.parameterization.SubsidiaryRepository;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;
import jakarta.ws.rs.NotFoundException;
import jakarta.ws.rs.core.Response;
import lombok.extern.jbosslog.JBossLog;

import java.util.List;

/**
 * Manages Source and SourceField entities for sandbox CSV uploads.
 * Unlike the production SourceService, this does NOT use subsidiary filters or SecurityIdentity.
 * Sandbox sources are identified by the table name which contains the user UUID.
 */
@ApplicationScoped
@JBossLog
public class SandboxSourceService {

    private static final String SANDBOX_SUBSIDIARY_NAME = "sandbox";
    private static final String SANDBOX_SUBSIDIARY_NIT = "sandbox";
    private static final String SANDBOX_SUBSIDIARY_CONTACT = "sandbox@sandbox.local";

    @Inject
    SourceRepository sourceRepository;

    @Inject
    SubsidiaryRepository subsidiaryRepository;

    @Inject
    SandboxCsvService sandboxCsvService;

    @Inject
    SandboxConfig sandboxConfig;

    /**
     * Create a Source + SourceFields for a sandbox CSV table.
     * Uses a dedicated "sandbox" subsidiary since the source table requires a non-null subsidiary.
     */
    @Transactional
    public Source createSandboxSource(String tableName, String userUuid) {
        var columns = sandboxCsvService.getTableColumns(tableName);
        if (columns.isEmpty()) {
            throw ApiException.builder()
                    .code("SANDBOX_TABLE_NO_COLUMNS")
                    .message("Sandbox table has no columns or doesn't exist")
                    .status(Response.Status.BAD_REQUEST)
                    .build();
        }

        var sandboxSubsidiary = getOrCreateSandboxSubsidiary();

        var source = Source.builder()
                .name(tableName)
                .sourceTable(tableName)
                .subsidiary(sandboxSubsidiary)
                .build();

        var fields = columns.stream().map(col -> SourceField.builder()
                .name(col.name())
                .internalType(col.type())
                .source(source)
                .build()
        ).toList();

        source.sourceFields = fields;
        sourceRepository.persistAndFlush(source);
        return source;
    }

    /**
     * Finds or creates the dedicated sandbox subsidiary.
     */
    private Subsidiary getOrCreateSandboxSubsidiary() {
        return subsidiaryRepository.find("name", SANDBOX_SUBSIDIARY_NAME)
                .firstResultOptional()
                .orElseGet(() -> {
                    var sub = Subsidiary.builder()
                            .name(SANDBOX_SUBSIDIARY_NAME)
                            .nit(SANDBOX_SUBSIDIARY_NIT)
                            .contact(SANDBOX_SUBSIDIARY_CONTACT)
                            .build();
                    subsidiaryRepository.persistAndFlush(sub);
                    log.infof("Created sandbox subsidiary with id=%d", sub.id);
                    return sub;
                });
    }

    /**
     * Get a sandbox source by ID, verifying it belongs to the given user UUID.
     */
    public Source getSandboxSource(Long sourceId, String userUuid) {
        var source = sourceRepository.findByIdOptional(sourceId)
                .orElseThrow(() -> new NotFoundException("Source not found"));

        String uuidPart = userUuid.replace("-", "");
        if (!source.sourceTable.endsWith("_" + uuidPart)) {
            throw ApiException.builder()
                    .code("SANDBOX_UNAUTHORIZED_SOURCE")
                    .message("Source does not belong to this sandbox user")
                    .status(Response.Status.FORBIDDEN)
                    .build();
        }
        return source;
    }

    /**
     * List all sources belonging to a sandbox user
     */
    public List<Source> getUserSources(String userUuid) {
        String uuidPart = userUuid.replace("-", "");
        return sourceRepository.find("sourceTable LIKE ?1", "%" + uuidPart).list();
    }

    /**
     * Delete all sources belonging to a sandbox user
     */
    @Transactional
    public void deleteUserSources(String userUuid) {
        var sources = getUserSources(userUuid);
        for (var source : sources) {
            sourceRepository.delete(source);
        }
        log.infof("Deleted %d sandbox source entities for user %s", sources.size(), userUuid);
    }
}

