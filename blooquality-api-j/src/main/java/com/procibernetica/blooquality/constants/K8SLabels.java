package com.procibernetica.blooquality.constants;

public class K8SLabels {
    private K8SLabels(){}
    public static final String BLOO_TENANT = "blootech.co/tenant";
    public static final String BLOOQUALITY_JOB_TYPE = "blooquality.com/jobType";
    public static final String BLOOQUALITY_SOURCE = "blooquality.com/source";
    public static final String BLOOQUALITY_SANDBOX_USER = "blooquality.com/sandbox-user";
    /** Label added by the Kubeflow Spark Operator to every pod it spawns, value = SparkApplication resource name */
    public static final String SPARK_APP_NAME_LABEL = "sparkoperator.k8s.io/app-name";
}
