package com.procibernetica.blooquality.resolver;

import com.procibernetica.blooquality.service.interfaces.DatabaseConfigProvider;
import io.agroal.api.AgroalDataSource;
import io.agroal.api.configuration.supplier.AgroalDataSourceConfigurationSupplier;
import io.agroal.api.security.NamePrincipal;
import io.agroal.api.security.SimplePassword;
import io.agroal.narayana.NarayanaTransactionIntegration;
import io.quarkus.arc.profile.IfBuildProfile;
import io.quarkus.hibernate.orm.PersistenceUnitExtension;
import io.quarkus.hibernate.orm.runtime.customized.QuarkusConnectionProvider;
import io.quarkus.hibernate.orm.runtime.tenant.TenantConnectionResolver;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.transaction.TransactionManager;
import jakarta.transaction.TransactionSynchronizationRegistry;
import org.eclipse.microprofile.config.inject.ConfigProperty;
import org.hibernate.engine.jdbc.connections.spi.ConnectionProvider;

import java.sql.SQLException;
import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;

/**
 * This class overrides the default Bean provided by Quarkus to generate the connections to the db.
 * By default, quarkus tenants are hardcoded in the properties/yaml file, the override of this bean
 * provides generic dynamic connection to the data source by tenantId, that in this context is the
 * keycloak org
 */
@ApplicationScoped
@PersistenceUnitExtension
@IfBuildProfile(anyOf = {"prod", "dev"})
public class InternalTenantConnectionResolver implements TenantConnectionResolver {
    @Inject
    DatabaseConfigProvider dbConfigProvider;

    @Inject
    TransactionManager txManager;

    @Inject
    TransactionSynchronizationRegistry txSyncRegistry;

    @ConfigProperty(name = "gcp.iamuser", defaultValue = "blooquality-api@blooprod.iam")
    String gcpIamUser;

    private final ConcurrentHashMap<String, ConnectionProvider> poolCache = new ConcurrentHashMap<>();

    @Override
    public ConnectionProvider resolve(String tenantId) {
        return poolCache.computeIfAbsent(tenantId, this::getConnection);
    }

    private ConnectionProvider getConnection(String tenantId){
        var config = this.dbConfigProvider.getDatabaseConfig(tenantId);
        if (config.host() == null) {
            throw new IllegalStateException(
                "Null host for tenant '" + tenantId + "' — check etcd key /blooquality/config_db/" + tenantId);
        }
        if (config.name() == null) {
            throw new IllegalStateException(
                "Null database name for tenant '" + tenantId + "' — check etcd key /blooquality/config_db/" + tenantId);
        }
        String jdbcUrl;
        if(config.user().isPresent() && config.pass().isPresent()){
            // Normal postgres user
            jdbcUrl = String.format("jdbc:postgresql://%s:5432/%s?ssl=require",
                    config.host(),
                    config.name()
            );
        }else{
            // Cloudsql IAM user
            jdbcUrl = String.format("jdbc:postgresql:///%s",
                    config.name()
            );
        }
        var dataSourceConfiguration = new AgroalDataSourceConfigurationSupplier();
        var poolConfiguration = dataSourceConfiguration.connectionPoolConfiguration();
        var connectionFactoryConfiguration = poolConfiguration.connectionFactoryConfiguration();

        var txIntegration = new NarayanaTransactionIntegration(txManager, txSyncRegistry, null, false, null);
        poolConfiguration
                .initialSize(1)
                .maxSize(2)
                .minSize(1)
                .maxLifetime(Duration.ofMinutes(2))
                .idleValidationTimeout(Duration.ofMinutes(1))
                .acquisitionTimeout(Duration.ofSeconds(15))
                .transactionIntegration(txIntegration);


        if(config.user().isPresent() && config.pass().isPresent()){
            connectionFactoryConfiguration
                    .principal(config.user().get())
                    .credential(config.pass().get())
                    .jdbcUrl(jdbcUrl);
        }else{
            // REF: https://cloud.google.com/sql/docs/postgres/iam-logins#java-jdbc
            // Add the quarkus config for the cloudsql connector to work
            connectionFactoryConfiguration
                    .principal(new NamePrincipal(this.gcpIamUser))
                    .credential(new SimplePassword("quarkus")) // Needed as per driver validation but not used thus the hardcoded value
                    .jdbcProperty("cloudSqlInstance", config.host())
                    .jdbcProperty("socketFactory", "com.google.cloud.sql.postgres.SocketFactory")
                    .jdbcProperty("enableIamAuth", "true")
                    .jdbcProperty("sslmode", "disable")
                    .jdbcProperty("cloudSqlRefreshStrategy", "lazy")
                    .jdbcUrl(jdbcUrl);
        }
        try {
            return new QuarkusConnectionProvider(AgroalDataSource.from(dataSourceConfiguration.get()));
        } catch (SQLException e) {
            throw new RuntimeException(e);
        }
    }
}
