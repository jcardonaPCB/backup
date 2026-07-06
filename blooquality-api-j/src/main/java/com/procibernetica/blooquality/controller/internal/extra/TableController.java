package com.procibernetica.blooquality.controller.internal.extra;

import com.procibernetica.blooquality.service.TableService;
import io.smallrye.common.annotation.RunOnVirtualThread;
import jakarta.annotation.security.RolesAllowed;
import jakarta.inject.Inject;
import jakarta.ws.rs.Consumes;
import jakarta.ws.rs.GET;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.core.MediaType;

import java.util.List;

@Path("/tables")
@Consumes(value = MediaType.APPLICATION_JSON)
@Produces(value = MediaType.APPLICATION_JSON)
@RolesAllowed("admin")
@RunOnVirtualThread
public class TableController {
    @Inject
    TableService tableService;


    @GET
    public List<String> getTables(){
        return this.tableService.getTables();
    }
}
