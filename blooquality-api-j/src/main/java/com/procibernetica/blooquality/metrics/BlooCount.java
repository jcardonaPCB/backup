package com.procibernetica.blooquality.metrics;

import jakarta.enterprise.util.Nonbinding;
import jakarta.interceptor.InterceptorBinding;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

/**
 * This is a custom annotation that works with the micrometer prometheus exporter so is easy to export tenant specific
 * metrics
 */
@InterceptorBinding
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.METHOD, ElementType.TYPE})
public @interface BlooCount {
    // Name of the metric
    @Nonbinding String name() default "";
    // static tags
    @Nonbinding String[] tags() default {};
}
