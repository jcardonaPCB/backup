package com.procibernetica.blooquality.dto.response.internal.parameterization;

import com.procibernetica.blooquality.dto.response.internal.BaseEntityDTO;
import com.procibernetica.blooquality.dto.response.internal.extra.BlooUser;

import java.util.List;

public class SubsidiaryResponse extends BaseEntityDTO {
    public String name;
    public String nit;
    public String contact;
    public List<BlooUser> users;
}
