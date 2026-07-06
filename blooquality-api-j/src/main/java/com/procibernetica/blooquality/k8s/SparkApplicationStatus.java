package com.procibernetica.blooquality.k8s;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;

/**
 * Status of a sparkapp provided by kubeflow spark operator, not all fields are implemented only those what i consider
 * useful atm
 */
@Builder
@NoArgsConstructor
@AllArgsConstructor
@JsonIgnoreProperties(ignoreUnknown = true)
public class SparkApplicationStatus {

    public enum ApplicationStateType {
        COMPLETED, FAILED, SUBMISSION_FAILED, FAILING, INVALIDATING, RUNNING, PENDING_RERUN, SUBMITTED,
        SUCCEEDING, UNKNOWN
    }

    public static class ApplicationState{
        public ApplicationStateType state;
        public String errorMessage;
    }
    public String sparkApplicationId;
    public String submissionID;
    public ApplicationState applicationState;

}
