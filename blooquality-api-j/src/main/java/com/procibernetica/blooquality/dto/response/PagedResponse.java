package com.procibernetica.blooquality.dto.response;

import lombok.Builder;
import java.util.List;

@Builder
public class PagedResponse <T>{
    public List<T> data;
    public long total;
}