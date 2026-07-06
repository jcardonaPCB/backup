# Blooquality 

Current architecture implementation: FullStack app written in NextJS with a python backend that queues jobs into the dataproc cluster. The nextjs app manages entities, cronjobs, logs reading and job requests to the python api    

## Consideration
Due to the lack of direct security in the apis, the nextjs app acts as a 'proxy' (not in a real way because cors) to the apis, this makes so is necessary to have double security on the nextjs backend (API handlers with JWKS checking per request) this makes so is not really beneficial to make SSR and using react suspense. When a ingress or a api gateway is present is advisable to move from client rendering to SSR with suspense for performance.

## Important dependencies
- [ky](https://github.com/sindresorhus/ky): Fetch wrapper with capacity to extend it
- [react-form-hooks](https://github.com/react-hook-form/react-hook-form): Management of forms, submit, parsing, etc
- [@tanstack/query](https://github.com/tanstack/query): Asynchronous state management for doing queries and mutations
- [@tanstack/table](https://github.com/tanstack/table): React hook for managing a table
- [authjs](https://github.com/nextauthjs/next-auth): Auth control via the OIDC standard
- [jose](https://github.com/panva/jose): JWKS sign and issuer checker to control access to the api handlers via OIDC protocol
- [shadcn](github.com/shadcn-ui/ui): Internal components and styles. If necessary is possible to make an internal component library

## Env
The [.env.example](.env.example) file contains the mandatory ENV variables the project needs in order to run. At runtime zod is going to parse them and if any are absent is going to throw an exception. Is currently not the case but Nextjs provides a prefix for [client side env](https://nextjs.org/docs/app/building-your-application/configuring/environment-variables#bundling-environment-variables-for-the-browser) that need to be know at **builtime**, the [Dockerfile](Dockerfile) needs to be updated in order to accept a build arg (_commented in the dockerfile_ ) .In gcp's cloudbuild the trigger should accept that arg or the env will be undefined on runtime, it doesnt matter if the env is passed as a container var.
On local copy the _.env.example_ file as _.env_ and put the desired env, nextjs is going to inject them automatically

## How to deploy

The deployment is done by containers on GCP's cloudrun, on development the secret env could be normal env, on prod **SHOULD BE SECRETS** on secret manager for security.
There are some steps to be done before deploying the service:

### Service account
The service needs a service account with the following roles:
- roles/storage.objectViewer
- roles/secretmanager.secretAccessor (Only on prod mode, on dev is not necessary)

On local development should use [service account impersonation](https://cloud.google.com/docs/authentication/use-service-account-impersonation) **avoid at all cost the use of json keys**, this is directly discouraged by the documentation

### Client account on the OIDC provider
Currently is keycloak, so a client account needs to be created beforehand on the desired realm. The credentials are passed as env and the server is going to check them at runtime. The server doesnt check the validity of the credentials until some request to the OIDC provider is made, take that into account.

### User with role access
Any user that wants to access the service need to have the 'user' role on the active realm on the created client. Otherwise the server is going to return 403 (Forbidden)
