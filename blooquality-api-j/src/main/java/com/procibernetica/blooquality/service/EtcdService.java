package com.procibernetica.blooquality.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.procibernetica.blooquality.service.interfaces.DatabaseConfigProvider;
import io.agroal.api.security.NamePrincipal;
import io.agroal.api.security.SimplePassword;
import io.etcd.jetcd.ByteSequence;
import io.etcd.jetcd.Client;
import io.micrometer.core.instrument.config.InvalidConfigurationException;
import io.quarkus.runtime.annotations.RegisterForReflection;
import jakarta.annotation.PreDestroy;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import lombok.extern.jbosslog.JBossLog;
import org.eclipse.microprofile.config.inject.ConfigProperty;


import java.nio.charset.StandardCharsets;
import java.util.Optional;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

@ApplicationScoped
@JBossLog
public class EtcdService implements DatabaseConfigProvider {

    private final String ROOT_KEY = "/blooquality/config_db/";

    private final Client client;

    @Inject
    ObjectMapper objectMapper;

    @RegisterForReflection
    record DatabaseEtcdConfig(
            String host,
            String name,
            String user,
            String pass
    ){}

    @Inject()
    public EtcdService(
            @ConfigProperty(name = "etcd.host") String host,
            @ConfigProperty(name = "etcd.user") Optional<String> user,
            @ConfigProperty(name = "etcd.pass") Optional<String> pass
    ) {
        if (user.isPresent() && pass.isPresent()) {
            this.client = Client.builder().endpoints(host)
                    .user(ByteSequence.from(user.get().getBytes()))
                    .password(ByteSequence.from(pass.get().getBytes()))
                    .build();
        } else {
            this.client = Client.builder().endpoints(host).build();
        }
    }

    /**
     * Get the key as Json from the etcd server
     *
     * @param tenant the key to lookup
     * @return A JsonNode to extract fields
     */
    private DatabaseEtcdConfig getKey(String tenant) {
        try {
            var keySeq = ByteSequence.from(this.ROOT_KEY + tenant, StandardCharsets.UTF_8);
            var response = client.getKVClient().get(ByteSequence.from(keySeq.getBytes())).get(4, TimeUnit.SECONDS);
            if (response.getKvs().isEmpty()) {
                throw new InvalidConfigurationException("Tenant has no config on etcd");
            }
            return this.objectMapper.readValue(response.getKvs().getFirst().getValue().getBytes(), DatabaseEtcdConfig.class);
        } catch (TimeoutException e) {
            log.error("Timeout when requesting etcd, maybe is down?");
            throw new RuntimeException("Timeout");
        } catch (InvalidConfigurationException e) {
            log.error("Tenant was not found on etcd, bad config, check etcd");
            throw e;
        } catch (IllegalArgumentException e){
            log.error("Failed to map the provided etcd value as a valid config, check etcd KV store");
            throw e;
        }
        catch (Exception e) {
            throw new RuntimeException("Failed to fetch JSON from etcd", e);
        }
    }

    @PreDestroy
    void destroy() {
        this.client.close();
    }

    @Override
    public DatabaseConfig getDatabaseConfig(String tenant) {
        var k = this.getKey(tenant);
        return new DatabaseConfig(
                k.host,
                k.name,
                k.user != null ? Optional.of(new NamePrincipal(k.user)): Optional.empty(),
                k.pass != null ? Optional.of(new SimplePassword(k.pass)): Optional.empty()
        );
    }
}