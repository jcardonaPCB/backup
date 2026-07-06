package com.procibernetica.blooquality.dto.response.config;

import com.procibernetica.blooquality.dto.response.internal.BaseEntityDTO;
import com.procibernetica.blooquality.dto.response.internal.parameterization.InformationAssetResponse;
import com.procibernetica.blooquality.entity.config.CronJobFrequency;
import com.procibernetica.blooquality.entity.config.CronJobType;

public class CronJobResponse extends BaseEntityDTO {
    public CronJobType type;
    public CronJobFrequency frequency;
    public InformationAssetResponse informationAsset;
}
