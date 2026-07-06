package com.procibernetica.blooquality.dto.views.externalrule;

import java.util.List;
import java.util.UUID;

public record GenConfigRequest(List<UUID> rules) {}