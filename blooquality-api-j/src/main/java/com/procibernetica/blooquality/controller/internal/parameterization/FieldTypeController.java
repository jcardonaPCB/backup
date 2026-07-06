package com.procibernetica.blooquality.controller.internal.parameterization;

import com.procibernetica.blooquality.dto.request.PaginationParams;
import com.procibernetica.blooquality.dto.request.internal.parameterization.FieldTypeRequest;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.internal.parameterization.FieldTypeResponse;
import com.procibernetica.blooquality.service.internal.parameterization.FieldTypeService;
import io.smallrye.common.annotation.RunOnVirtualThread;
import jakarta.annotation.security.RolesAllowed;
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.ws.rs.*;
import org.jboss.resteasy.reactive.RestResponse;

@Path("/field-type")
@RolesAllowed({"admin", "subsidiary_user"})
@RunOnVirtualThread
public class FieldTypeController {

    @Inject
    FieldTypeService fieldTypeService;

    @GET
    public PagedResponse<FieldTypeResponse> getFieldTypes(@BeanParam PaginationParams params){
        return this.fieldTypeService.getFieldTypes(params);
    }

    @POST
    public FieldTypeResponse createFieldType(@Valid FieldTypeRequest request){
        return this.fieldTypeService.createFieldType(request);
    }

    @PUT
    @Path("/{ft_id}")
    public FieldTypeResponse createFieldType(@Valid FieldTypeRequest request, @PathParam("ft_id") Long id){
        return this.fieldTypeService.updateFieldType(request, id);
    }

    @DELETE
    @Path("/{ft_id}")
    public RestResponse<Void> createFieldType(@PathParam("ft_id") Long id){
        this.fieldTypeService.deleteFieldType(id);
        return RestResponse.noContent();
    }
}
