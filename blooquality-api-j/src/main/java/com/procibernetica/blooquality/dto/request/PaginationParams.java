package com.procibernetica.blooquality.dto.request;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.ws.rs.QueryParam;

public class PaginationParams {
    @Min(0)
    @QueryParam("page")
    public int page = 0;

    @Min(10)
    @Max(200)
    @QueryParam("size")
    public int size = 10;
}
