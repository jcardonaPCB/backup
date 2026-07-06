package com.procibernetica.blooquality.entity.internal.parameterization;

import com.procibernetica.blooquality.entity.internal.BaseEntity;
import com.procibernetica.blooquality.entity.internal.rule.AIEnrichRule;
import com.procibernetica.blooquality.entity.internal.rule.AIFunRule;
import com.procibernetica.blooquality.entity.internal.rule.FieldRule;
import com.procibernetica.blooquality.entity.internal.rule.PythonFunRule;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToMany;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.NoArgsConstructor;
import org.hibernate.annotations.*;

import java.util.LinkedList;
import java.util.List;

@Entity
@Table(schema = "bq_internal")
@Builder
@AllArgsConstructor
@NoArgsConstructor
@FilterDef(
        name = "subsidiaryChain",
        parameters = @ParamDef(name = "subsidiaries", type = Long.class),
        applyToLoadByKey = true
)
@Filter(
        name = "subsidiaryChain",
        condition = """
                EXISTS (
                    SELECT 1 FROM bq_internal.source s
                    WHERE s.id = source_id AND
                    (s.subsidiary_id in (:subsidiaries) or s.subsidiary_id is null)
                )
                """
        // This didnt work for some reason
//        aliases = {
//                @SqlFragmentAlias(alias="source", entity = Source.class),
//                @SqlFragmentAlias(alias="field", entity = SourceField.class)
//        }
)

public class SourceField extends BaseEntity {
    @Column(nullable = false)
    public String name; //Name of the source column
    @Column(nullable = false)
    public String internalType;
    public String friendlyName;

    @ManyToOne
    @JoinColumn(nullable = false)
    public Source source;
    @ManyToOne
    public FieldType type;
    @ManyToMany(mappedBy = "sourceFields")
    @OnDelete(action = OnDeleteAction.CASCADE)
    @Builder.Default
    public List<FieldRule> rules = new LinkedList<>();

    @ManyToMany(mappedBy = "sourceFields")
    @OnDelete(action = OnDeleteAction.CASCADE)
    @Builder.Default
    public List<PythonFunRule> pythonFunRule = new LinkedList<>();

    @ManyToMany(mappedBy = "sourceFields")
    @OnDelete(action = OnDeleteAction.CASCADE)
    @Builder.Default
    public List<AIFunRule> aiFunRule = new LinkedList<>();

    @ManyToMany(mappedBy = "sourceFields")
    @OnDelete(action = OnDeleteAction.CASCADE)
    @Builder.Default
    public List<AIEnrichRule> aiEnrichRule = new LinkedList<>();
}
