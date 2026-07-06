package com.procibernetica.blooquality.dto.response.internal.remediation;

import com.procibernetica.blooquality.dto.response.internal.BaseEntityDTO;
import com.procibernetica.blooquality.dto.response.internal.diagnosis.FindingResponse;
import com.procibernetica.blooquality.dto.response.internal.rules.RuleResponse;
import com.procibernetica.blooquality.entity.internal.remediation.FixPlanActionType;
import com.procibernetica.blooquality.entity.internal.remediation.FixPlanPriority;
import com.procibernetica.blooquality.entity.internal.remediation.FixPlanStatus;

public class FixPlanResponse extends BaseEntityDTO {
    public FixPlanActionType actionType;
    public String qualityManager;
    public FixPlanPriority priority;
    public FixPlanStatus status;
    public String comments;
    public FindingResponse finding;
    public RuleResponse fixRule;
}

