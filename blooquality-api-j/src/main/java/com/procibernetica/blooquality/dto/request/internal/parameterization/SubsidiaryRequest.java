package com.procibernetica.blooquality.dto.request.internal.parameterization;

import com.procibernetica.blooquality.dto.request.internal.extra.BlooUserRequest;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Pattern;
import lombok.Builder;

import java.util.List;

@Builder
public class SubsidiaryRequest {
    @NotEmpty
    public String name;
    @Pattern(regexp = "^\\d{5,10}(-\\d)?$")
    public String nit;
    @Pattern(regexp = "^\\d{7,10}")
    public String contact;
    public List<BlooUserRequest> users;
}
