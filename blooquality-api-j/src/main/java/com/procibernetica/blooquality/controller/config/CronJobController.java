package com.procibernetica.blooquality.controller.config;

import com.procibernetica.blooquality.dto.request.config.CronJobRequest;
import com.procibernetica.blooquality.dto.request.queryparams.config.CronJobParams;
import com.procibernetica.blooquality.dto.response.PagedResponse;
import com.procibernetica.blooquality.dto.response.config.CronJobResponse;
import com.procibernetica.blooquality.service.config.CronJobService;
import io.smallrye.common.annotation.RunOnVirtualThread;
import jakarta.annotation.security.RolesAllowed;
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.ws.rs.*;
import org.jboss.resteasy.reactive.RestResponse;

import java.util.Map;

@Path("cron-jobs")
@RolesAllowed("admin")
@RunOnVirtualThread
public class CronJobController {
    @Inject
    CronJobService cronJobService;

    @GET
    public PagedResponse<CronJobResponse> getCronJobs( @BeanParam  CronJobParams params){
        return this.cronJobService.getCronJobs(params);
    }

    @POST
    public CronJobResponse createCronJob(@Valid CronJobRequest request){
        return this.cronJobService.createCronJob(request);
    }

    @Path("/{cj_id}")
    @PUT
    public CronJobResponse updateCronJob(@Valid CronJobRequest request, @PathParam("cj_id") Long id){
        return this.cronJobService.updateCronJob(request, id);
    }

    @Path("/{cj_id}")
    @DELETE
    public RestResponse<Void> deleteCronJob(@PathParam("cj_id") Long id){
        this.cronJobService.deleteCronJob(id);
        return RestResponse.noContent();
    }

    /**
     * Mocked
     */
    @Path("/{cj_id}")
    @PATCH
    public RestResponse<Map<String, String>> updateCronJob(@PathParam("cj_id") Long id){
        return RestResponse.accepted(Map.of("message", "Trabajo encolado", "status", "mocked"));
    }
}
