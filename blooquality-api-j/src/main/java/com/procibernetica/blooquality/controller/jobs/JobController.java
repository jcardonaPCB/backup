package com.procibernetica.blooquality.controller.jobs;

import com.procibernetica.blooquality.constants.K8SLabels;
import com.procibernetica.blooquality.dto.notebooks.NotebookConfig;
import com.procibernetica.blooquality.dto.request.process.JobRequest;
import com.procibernetica.blooquality.dto.response.process.JobStatusResponse;
import com.procibernetica.blooquality.entity.internal.JobType;
import com.procibernetica.blooquality.metrics.BlooCount;
import com.procibernetica.blooquality.service.process.DiagRemService;
import com.procibernetica.blooquality.service.process.JobService;
import com.procibernetica.blooquality.service.process.ProfilingService;
import io.smallrye.common.annotation.RunOnVirtualThread;
import jakarta.annotation.security.RolesAllowed;
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.MediaType;
import org.jboss.resteasy.reactive.RestResponse;

import java.util.List;
import java.util.Map;

@Path("/jobs")
@RolesAllowed("admin")
@RunOnVirtualThread
@Consumes(MediaType.APPLICATION_JSON)
@Produces(MediaType.APPLICATION_JSON)
public class JobController {

    @Inject
    JobService jobService;

    @Inject
    DiagRemService diagRemService;

    @Inject
    ProfilingService profilingService;

    @GET
    public List<JobStatusResponse> getJobs(@NotNull  @QueryParam("jobType") JobType type){
        return this.jobService.getJobStatuses(Map.of(K8SLabels.BLOOQUALITY_JOB_TYPE, type.toString().toLowerCase()));
    }

    /**
     * This should be cachable, generating the config is not that bad but this is just to help the front
     * @param type
     * @return
     */
    @GET
    @Path("/preconfig")
    public NotebookConfig checkConfig(@NotNull @QueryParam("jobType") JobType type, @NotNull @QueryParam("sourceId") Long sourceId){
        var req = new JobRequest();
        req.sourceId = sourceId;
        return this.diagRemService.genJobConfig(type, req);
    }

    @POST
    @Path("/profiling")
    @BlooCount(name = "bloo_blooquality_process_started", tags = {"jobType","profiling"})
    public RestResponse<Map<String, String>> runProfiling(@Valid JobRequest request){
        this.profilingService.runProfiling(request);
        return RestResponse.accepted(Map.of("status", "queued"));
    }

    @POST
    @Path("/run-diag")
    @BlooCount(name = "bloo_blooquality_process_started", tags = {"jobType","diagnosis"})
    public RestResponse<Map<String, String>> runDiag(@Valid JobRequest request) {
        diagRemService.runJob(JobType.DIAGNOSIS, request);
        return RestResponse.accepted(Map.of("status", "queued"));
    }

    @POST()
    @Path("/run-rem")
    @BlooCount(name = "bloo_blooquality_process_started", tags = {"jobType","remediation"})
    public RestResponse<Map<String, String>> runRem(@Valid JobRequest request){
        diagRemService.runJob(JobType.REMEDIATION,request);
        return RestResponse.accepted(Map.of("status", "queued"));
    }
}
