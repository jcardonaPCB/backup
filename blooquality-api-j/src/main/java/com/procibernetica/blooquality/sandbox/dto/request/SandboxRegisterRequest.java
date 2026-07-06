package com.procibernetica.blooquality.sandbox.dto.request;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;

public class SandboxRegisterRequest {
    @NotBlank(message = "Email is required")
    @Email(message = "Must be a valid email address")
    public String email;
}

