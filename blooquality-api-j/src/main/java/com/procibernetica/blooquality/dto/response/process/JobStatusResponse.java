package com.procibernetica.blooquality.dto.response.process;

import com.procibernetica.blooquality.k8s.SparkApplicationStatus;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;

@Builder
@AllArgsConstructor
@NoArgsConstructor
public class JobStatusResponse {
    public String sparkApplicationId;
    public String creationTimestamp;
    public SparkApplicationStatus.ApplicationStateType state;
}
