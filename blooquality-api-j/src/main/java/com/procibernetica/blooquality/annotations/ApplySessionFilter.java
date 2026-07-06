package com.procibernetica.blooquality.annotations;

import jakarta.enterprise.util.Nonbinding;
import jakarta.interceptor.InterceptorBinding;

import java.lang.annotation.*;

/**
 * Annotation to intercept and inject the hibernate session with the named filter
 * this is to avoid dealing with hibernate/quarkus panache session factory internals that aren't even
 * directly supported, so a method could be annotated with this and expect a no change on the internal behaviour
 * @implNote The only current supported filters are those that receive a list of subsidiaries (Long ids)
 */
@Inherited
@InterceptorBinding
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.METHOD, ElementType.TYPE})
public @interface ApplySessionFilter {
    @Nonbinding String name() default "";
}
