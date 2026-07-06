package com.procibernetica.blooquality.metrics;

import com.procibernetica.blooquality.config.JobsConfig;
import com.procibernetica.blooquality.constants.K8SLabels;
import com.procibernetica.blooquality.k8s.SparkApplication;
import com.procibernetica.blooquality.k8s.SparkApplicationStatus.ApplicationStateType;
import io.fabric8.kubernetes.api.model.Pod;
import io.fabric8.kubernetes.api.model.metrics.v1beta1.PodMetrics;
import io.fabric8.kubernetes.client.KubernetesClient;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.quarkus.scheduler.Scheduled;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import lombok.extern.jbosslog.JBossLog;
import org.eclipse.microprofile.config.inject.ConfigProperty;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.util.EnumSet;
import java.util.List;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Periodically samples CPU and memory usage of running Spark jobs from the Kubernetes Metrics API
 * and publishes them as Micrometer counters for scraping by Google Managed Prometheus.
 *
 * <p>Metrics exposed:
 * <ul>
 *   <li>{@code blooquality_job_cpu_millicore_seconds_total{tenant, job_type}} – accumulated CPU
 *       millicore-seconds consumed by all pods of a running job.</li>
 *   <li>{@code blooquality_job_memory_mebibyte_seconds_total{tenant, job_type}} – accumulated
 *       memory MiB-seconds consumed by all pods of a running job.</li>
 *   <li>{@code blooquality_job_completed_total{tenant, job_type, status}} – counted once per
 *       job when it first reaches a terminal state.</li>
 * </ul>
 *
 * <p>The collection interval defaults to 30 s and can be overridden via
 * {@code jobs.metrics.collection-interval} (e.g. {@code 60s}).
 */
@ApplicationScoped
@JBossLog
public class SparkJobMetricsCollector {

    /** States for which we actively collect pod-level resource metrics. */
    private static final Set<ApplicationStateType> ACTIVE_STATES = EnumSet.of(
            ApplicationStateType.RUNNING,
            ApplicationStateType.SUBMITTED
    );

    /** Terminal states that trigger the job-completed counter (counted only once per job). */
    private static final Set<ApplicationStateType> TERMINAL_STATES = EnumSet.of(
            ApplicationStateType.COMPLETED,
            ApplicationStateType.SUCCEEDING,
            ApplicationStateType.FAILED,
            ApplicationStateType.FAILING,
            ApplicationStateType.SUBMISSION_FAILED
    );

    @Inject
    KubernetesClient k8s;

    @Inject
    MeterRegistry registry;

    @Inject
    JobsConfig jobsConfig;

    /**
     * Duration of a single collection cycle – used to convert an instantaneous CPU/memory
     * reading into a time-integral (millicore-seconds / MiB-seconds). Must match the
     * {@code @Scheduled} {@code every} expression.
     */
    @ConfigProperty(name = "jobs.metrics.collection-interval", defaultValue = "30s")
    Duration collectionInterval;

    /**
     * Tracks the UIDs of jobs that have already been counted in the completed counter so
     * we don't double-count across scheduler ticks. Entries are purged after 24 h by
     * {@link #cleanupCountedApps()}.
     */
    private final ConcurrentHashMap<String, Instant> countedApps = new ConcurrentHashMap<>();

    // -------------------------------------------------------------------------
    // Scheduled collection
    // -------------------------------------------------------------------------

    /**
     * Main collection tick.  Lists all SparkApplications in the Spark namespace, then:
     * <ol>
     *   <li>For RUNNING / SUBMITTED apps – queries the Kubernetes Metrics API for their pods
     *       and accumulates CPU & memory counters.</li>
     *   <li>For terminal-state apps that haven't been counted yet – increments the
     *       completed counter and marks the app so it won't be counted again.</li>
     * </ol>
     */
    @Scheduled(every = "{jobs.metrics.collection-interval:30s}")
    void collectJobMetrics() {
        List<SparkApplication> apps;
        try {
            apps = k8s.resources(SparkApplication.class)
                    .inNamespace(jobsConfig.namespace())
                    .list()
                    .getItems();
        } catch (Exception e) {
            log.warnf("SparkJobMetricsCollector: could not list SparkApplications – %s", e.getMessage());
            return;
        }

        long intervalSeconds = collectionInterval.toSeconds();
        if (intervalSeconds <= 0) {
            intervalSeconds = 30; // safety fallback
        }

        for (var app : apps) {
            var status = app.getStatus();
            var labels = app.getMetadata().getLabels();
            if (labels == null) continue;

            String tenant  = labels.getOrDefault(K8SLabels.BLOO_TENANT, "unknown");
            String jobType = labels.getOrDefault(K8SLabels.BLOOQUALITY_JOB_TYPE, "unknown");

            // ---- terminal state: count completion once ----
            if (status != null && status.applicationState != null
                    && TERMINAL_STATES.contains(status.applicationState.state)) {
                String uid = app.getMetadata().getUid();
                if (uid != null && countedApps.putIfAbsent(uid, Instant.now()) == null) {
                    Counter.builder("blooquality_job_completed_total")
                            .description("Total number of Spark jobs that reached a terminal state per tenant, job type, and final status")
                            .tag("tenant", tenant)
                            .tag("job_type", jobType)
                            .tag("status", status.applicationState.state.name().toLowerCase())
                            .register(registry)
                            .increment();
                }
                continue; // no pod metrics needed for completed jobs
            }

            // ---- active state: accumulate resource usage ----
            if (status == null || status.applicationState == null
                    || !ACTIVE_STATES.contains(status.applicationState.state)) {
                continue;
            }

            collectPodResourceMetrics(app.getMetadata().getName(), tenant, jobType, intervalSeconds);
        }
    }

    /**
     * Queries the Kubernetes Metrics API for all pods belonging to a given SparkApplication
     * and increments the CPU and memory counters based on the current snapshot.
     *
     * <p>The Metrics API returns an instantaneous reading.  Multiplying by the collection
     * interval approximates the time-integral (millicore-seconds / MiB-seconds) between
     * two consecutive samples.
     */
    private void collectPodResourceMetrics(String appName, String tenant, String jobType, long intervalSeconds) {
        // PodMetricOperation does not support withLabel, so we first resolve
        // the pod names via the regular pods API and then fetch metrics by name.
        List<Pod> pods;
        try {
            pods = k8s.pods()
                    .inNamespace(jobsConfig.namespace())
                    .withLabel(K8SLabels.SPARK_APP_NAME_LABEL, appName)
                    .list()
                    .getItems();
        } catch (Exception e) {
            log.debugf("SparkJobMetricsCollector: could not list pods for app %s – %s", appName, e.getMessage());
            return;
        }

        if (pods.isEmpty()) {
            return;
        }

        Counter cpuCounter = Counter.builder("blooquality_job_cpu_millicore_seconds_total")
                .description("Accumulated CPU millicore-seconds consumed by Spark job pods per tenant and job type")
                .baseUnit("millicore-seconds")
                .tag("tenant", tenant)
                .tag("job_type", jobType)
                .register(registry);

        Counter memCounter = Counter.builder("blooquality_job_memory_mebibyte_seconds_total")
                .description("Accumulated memory MiB-seconds consumed by Spark job pods per tenant and job type")
                .baseUnit("MiB-seconds")
                .tag("tenant", tenant)
                .tag("job_type", jobType)
                .register(registry);

        for (Pod pod : pods) {
            String podName = pod.getMetadata().getName();
            PodMetrics podMetrics;
            try {
                podMetrics = k8s.top().pods()
                        .inNamespace(jobsConfig.namespace())
                        .withName(podName)
                        .metric();
            } catch (Exception e) {
                // Metrics API might not be enabled in all environments
                log.warnf("SparkJobMetricsCollector: could not fetch metrics for pod %s (app %s) – %s", podName, appName, e.getMessage());
                continue;
            }

            if (podMetrics == null || podMetrics.getContainers() == null) continue;

            for (var container : podMetrics.getContainers()) {
                var usage = container.getUsage();
                if (usage == null) continue;

                var cpuQuantity = usage.get("cpu");
                var memQuantity = usage.get("memory");

                if (cpuQuantity != null) {
                    try {
                        // getNumericalAmount() returns cores as BigDecimal; ×1000 → millicores
                        double cpuMillicores = cpuQuantity.getNumericalAmount()
                                .multiply(BigDecimal.valueOf(1000))
                                .doubleValue();
                        cpuCounter.increment(cpuMillicores * intervalSeconds);
                    } catch (Exception e) {
                        log.debugf("SparkJobMetricsCollector: failed to parse CPU quantity for pod %s – %s", podName, e.getMessage());
                    }
                }

                if (memQuantity != null) {
                    try {
                        // getNumericalAmount() returns bytes as BigDecimal; ÷(1024²) → MiB
                        double memMiB = memQuantity.getNumericalAmount()
                                .divide(BigDecimal.valueOf(1024L * 1024L), 4, RoundingMode.HALF_UP)
                                .doubleValue();
                        memCounter.increment(memMiB * intervalSeconds);
                    } catch (Exception e) {
                        log.debugf("SparkJobMetricsCollector: failed to parse memory quantity for pod %s – %s", podName, e.getMessage());
                    }
                }
            }
        }
    }

    // -------------------------------------------------------------------------
    // Housekeeping
    // -------------------------------------------------------------------------

    /**
     * Removes entries older than 24 hours from {@link #countedApps} so the map stays bounded.
     * SparkApplications are kept for 2 days ({@code timeToLiveSeconds = 172800}) before the
     * operator deletes them, so 24 h gives enough buffer while preventing unbounded growth.
     */
    @Scheduled(every = "1h")
    void cleanupCountedApps() {
        Instant cutoff = Instant.now().minus(Duration.ofHours(24));
        int removed = 0;
        var iter = countedApps.entrySet().iterator();
        while (iter.hasNext()) {
            if (iter.next().getValue().isBefore(cutoff)) {
                iter.remove();
                removed++;
            }
        }
        if (removed > 0) {
            log.debugf("SparkJobMetricsCollector: cleaned up %d stale entries from countedApps cache", removed);
        }
    }
}

