package com.procibernetica.blooquality.exception;

import jakarta.ws.rs.core.Response;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Getter;

/**
 * Custom Api Exception to communicate things to the front in a more idiomatic way
 */
@AllArgsConstructor
@Getter
@Builder
public class ApiException extends RuntimeException{
    private final String code;
    private final String message;
    private final Response.Status status;
}
