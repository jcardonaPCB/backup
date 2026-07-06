package com.procibernetica.blooquality.sandbox.dto.response;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;
import java.util.List;
@Builder
@AllArgsConstructor
@NoArgsConstructor
public class SandboxUploadResponse {
    public String tableName;
    public List<String> columns;
    public long rowCount;
    public Long sourceId;
}
