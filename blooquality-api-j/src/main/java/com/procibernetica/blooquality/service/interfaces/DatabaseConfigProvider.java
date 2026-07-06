package com.procibernetica.blooquality.service.interfaces;

import io.agroal.api.security.NamePrincipal;
import io.agroal.api.security.SimplePassword;

import java.util.Optional;

public interface DatabaseConfigProvider {

    // if user or pass is null assume that is an IAM auth mode, this is, host instead of an ip is a cloudsql instance name connection
    record DatabaseConfig(
            String host,
            String name,
            Optional<NamePrincipal> user,
            Optional<SimplePassword> pass
    ){}

    DatabaseConfig getDatabaseConfig(String tenant);
}
