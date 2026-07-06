package com.procibernetica.blooquality.sandbox.dto.response;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;
import java.util.List;
@Builder
@AllArgsConstructor
@NoArgsConstructor
public class SandboxTableResponse {
    public String tableName;
    public List<String> columns;
}
