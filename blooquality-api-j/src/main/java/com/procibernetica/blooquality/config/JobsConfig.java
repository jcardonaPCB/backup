package com.procibernetica.blooquality.config;

import io.smallrye.config.ConfigMapping;
import io.smallrye.config.WithDefault;

@ConfigMapping(prefix = "jobs")
public interface JobsConfig {
    @WithDefault("quality/spark-args/")
    String configPrefix();

    @WithDefault("bloo-spark")
    String namespace();

    @WithDefault("true")
    Boolean useYunikorn();

    @WithDefault("root.blooquality")
    String yunikornQueue();

    Image profiling();
    Image diagnosis();
    Image remediation();

    @WithDefault("4g")
    String memory();
    @WithDefault("6g")
    String memoryLimit();

    @WithDefault("512m")
    String memoryOverhead();

    @WithDefault("bloospark@blooprod.iam")
    String dbIamUser();

    @WithDefault("gs://blooprod-infra/quality/process-output")
    String outputBucket();

    @WithDefault("gs://blooprod-infra/quality/diagnosis-failed-records")
    String diagnosisFailedRecordsBucket();

    /**
     * Dynamic executor scaling based on estimated source table row count.
     * Thresholds and executor counts are tuned for n2d-standard-2 nodes (2 vCPU / 8 GiB) with up to 6 nodes.
     * Each executor pod requests 500m CPU + 2 GiB heap + 512 MiB overhead ≈ 2.5 GiB → 2 pods per node.
     * Max safe executors given 6 nodes (1 driver + 5 executor nodes × 2 pods) = 10; capped at 4 for stability.
     */
    Scaling scaling();

    interface Scaling {
        /** Row count below which the SMALL profile (1 executor) is used. */
        @WithDefault("1000000")
        long mediumThreshold();

        /** Row count above which the LARGE profile (4 executors) is used. */
        @WithDefault("50000000")
        long largeThreshold();

        /** Executor instances for tables with fewer than mediumThreshold rows. */
        @WithDefault("1")
        int smallExecutors();

        /** Executor instances for tables between mediumThreshold and largeThreshold rows. */
        @WithDefault("2")
        int mediumExecutors();

        /** Executor instances for tables with more than largeThreshold rows. */
        @WithDefault("4")
        int largeExecutors();
    }

    interface Image{
        String image();
        @WithDefault("latest")
        String tag();

        default String imageGen(){
            return image() + ":" + tag();
        }
    }
}
