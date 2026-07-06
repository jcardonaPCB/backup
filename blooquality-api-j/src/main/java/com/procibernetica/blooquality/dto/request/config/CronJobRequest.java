package com.procibernetica.blooquality.dto.request.config;

import com.procibernetica.blooquality.entity.config.CronJobFrequency;
import com.procibernetica.blooquality.entity.config.CronJobType;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

public class CronJobRequest {
    @NotNull
    public CronJobType type;
    @NotNull
    public CronJobFrequency frequency;
    @Min(0)
    public Long informationAssetId;

}
