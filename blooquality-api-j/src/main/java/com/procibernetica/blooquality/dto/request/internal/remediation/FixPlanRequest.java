package com.procibernetica.blooquality.dto.request.internal.remediation;

import com.procibernetica.blooquality.entity.internal.remediation.FixPlanActionType;
import com.procibernetica.blooquality.entity.internal.remediation.FixPlanPriority;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;

public class FixPlanRequest {
    @NotNull
    public FixPlanActionType actionType;
    @NotEmpty
    public String qualityManager;
    @NotNull
    public FixPlanPriority priority;
    @Min(1)
    public Long findingId;
    @Min(1)
    public Long fixRuleId;
    public String comments;
}
