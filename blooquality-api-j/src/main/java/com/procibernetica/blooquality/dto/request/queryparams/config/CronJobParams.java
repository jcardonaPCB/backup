package com.procibernetica.blooquality.dto.request.queryparams.config;

import com.procibernetica.blooquality.dto.request.PaginationParams;
import com.procibernetica.blooquality.entity.config.CronJobFrequency;
import com.procibernetica.blooquality.entity.config.CronJobType;
import io.quarkus.runtime.annotations.RegisterForReflection;
import jakarta.ws.rs.QueryParam;

@RegisterForReflection
public class CronJobParams extends PaginationParams {
    @QueryParam("id")
    public Long id;
    @QueryParam("type")
    public CronJobType type;
    @QueryParam("frequency")
    public CronJobFrequency frequency;
}
