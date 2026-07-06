package com.procibernetica.blooquality.annotations;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

/**
 * This is a simple annotation so the query maker can try to match the given relation and not fail with an hibernate Semantic Exception
 */
@Target(ElementType.FIELD)
@Retention(RetentionPolicy.RUNTIME)
public @interface QueryMakerRelation {
    String baseEntity(); // The queried entity name for the other relation
    String fieldName(); // The name of the field on the relation side
    boolean needsJoin() default true; // Is the criteria api needs to join or not @ManyToMany and @OneToMany needs this, if this is bad configured the criteria api is going to throw an error
}
