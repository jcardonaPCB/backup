package com.procibernetica.blooquality.k8s;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;

import java.util.List;
import java.util.Map;

@Builder
@NoArgsConstructor
@AllArgsConstructor
@JsonIgnoreProperties(ignoreUnknown = true)
public class SparkApplicationSpec {
    @Builder.Default
    public String type = "Python";
    @Builder.Default
    public String pythonVersion = "3";
    @Builder.Default
    public String mode = "cluster";
    public String image;
    public String imagePullPolicy;
    @Builder.Default
    public String mainApplicationFile = "local:///bloo/main.py";
    @Builder.Default
    public String sparkVersion = "4.0.0";
    public List<String> arguments;
    @Builder.Default
    public int timeToLiveSeconds = 172800; // 2 Days
    // There 2 are for the queue in prod via any scheduler (yunikorn is the current one)
    public String batchScheduler;
    public Map<String, Object> batchSchedulerOptions;
    public Map<String, String> sparkConf;

    // These 2 have some different fields but are not used so just use the https://github.com/kubeflow/spark-operator/blob/master/docs/api-docs.md#sparkpodspec one
    public SparkPodSpec driver;
    public SparkPodSpec executor;

//    @Builder.Default
//    public Map<String, String> nodeSelector = Map.of(
//            "cloud.google.com/gke-nodepool", "bloodev-pool-2"
//    );

    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    @JsonIgnoreProperties(ignoreUnknown = true)
    public static class SparkPodSpec{
        /** Number of instances. Only meaningful for executors; the driver is always 1 and the field is ignored by the operator for it. */
        @Builder.Default
        public int instances = 1;
        @Builder.Default
        public int cores = 1;
        @Builder.Default
        public String coreRequest = "500m";
        @Builder.Default
        public String coreLimit = "1000m";
        @Builder.Default
        public String memory = "4096m";
        @Builder.Default
        public String memoryLimit = "6144m";
        @Builder.Default
        public String memoryOverhead = "512m";
        @Builder.Default
        public String serviceAccount = "spark-operator-spark";

//        @Builder.Default
//        public List<Map<String, Object>> tolerations = List.of(
//                Map.of("key", "nvidia.com/gpu", "operator", "Exists", "effect", "NoSchedule")
////                Map.of("key", "cloud.google.com/gke-spot", "operator", "Exists", "effect", "NoSchedule")
//        );

        public Map<String, String> envVars;

        // This is hardcoded
        @Builder.Default
        Map<String, Object> securityContext = Map.of(
                "capabilities", Map.of("drop", List.of("ALL")),
                "runAsGroup", 185,
                "runAsUser", 185,
                "runAsNonRoot", true,
                "allowPrivilegeEscalation", false,
                "seccompProfile", Map.of("type", "RuntimeDefault")
        );
    }

}
