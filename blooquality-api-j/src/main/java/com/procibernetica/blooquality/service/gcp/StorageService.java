package com.procibernetica.blooquality.service.gcp;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.google.cloud.storage.BlobId;
import com.google.cloud.storage.BlobInfo;
import com.google.cloud.storage.StorageOptions;
import io.quarkus.security.identity.SecurityIdentity;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import lombok.extern.jbosslog.JBossLog;
import org.eclipse.microprofile.config.inject.ConfigProperty;

import java.util.UUID;

/**
 * Storage gcp service for interacting with the cloud bucket api
 * used to store the json config for the spark notebook
 */
@ApplicationScoped
@JBossLog
public class StorageService {

    @ConfigProperty(name = "gcp.bucket")
    String bucketName;

    @ConfigProperty(name = "gcp.project")
    String gcpProject;

    @Inject
    SecurityIdentity identity;

    @Inject
    ObjectMapper mapper;

    public String uploadConfig(Object data, String prefix){
        try {
            // The injected Storage object doesn't seem to work (401), so manual approach it is
            var storage = StorageOptions.newBuilder().setProjectId(gcpProject).build().getService();
            var json = this.mapper.writeValueAsBytes(data);
            var blobId = BlobId.of(bucketName, prefix + UUID.randomUUID() + "_" + identity.getAttribute("org") + ".json");
            var blobInfo = BlobInfo.newBuilder(blobId)
                    .setContentType("application/json")
                    .build();
            var blob = storage.create(blobInfo, json);
            return "gs://" + blob.getBucket() +"/"+ blob.getName();
        } catch (JsonProcessingException e) {
            log.error("Unable to parse config json to gcp");
            throw new RuntimeException(e);
        }
    }

    /**
     * Upload config for sandbox jobs (no SecurityIdentity required).
     * Uses the sandbox user UUID as identifier instead of the org claim.
     */
    public String uploadSandboxConfig(Object data, String prefix, String sandboxUserUuid) {
        try {
            var storage = StorageOptions.newBuilder().setProjectId(gcpProject).build().getService();
            var json = this.mapper.writeValueAsBytes(data);
            var blobId = BlobId.of(bucketName, prefix + UUID.randomUUID() + "_sandbox_" + sandboxUserUuid + ".json");
            var blobInfo = BlobInfo.newBuilder(blobId)
                    .setContentType("application/json")
                    .build();
            var blob = storage.create(blobInfo, json);
            return "gs://" + blob.getBucket() + "/" + blob.getName();
        } catch (JsonProcessingException e) {
            log.error("Unable to parse sandbox config json to gcp");
            throw new RuntimeException(e);
        }
    }

}
