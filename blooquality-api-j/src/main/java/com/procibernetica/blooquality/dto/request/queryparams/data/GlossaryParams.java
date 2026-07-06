package com.procibernetica.blooquality.dto.request.queryparams.data;

import com.procibernetica.blooquality.dto.request.PaginationParams;
import io.quarkus.runtime.annotations.RegisterForReflection;

@RegisterForReflection
public class GlossaryParams extends PaginationParams {
    public Long id;
    public String name;
}
