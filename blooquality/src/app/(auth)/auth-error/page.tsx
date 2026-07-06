import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { LucideCloudAlert, LucideCog, LucideLogOut, LucideShieldQuestion, LucideTicketX } from 'lucide-react';
import { SignInHeader } from '../components/header';
import { Button } from '@/components/ui/button';
import { redirect } from 'next/navigation';
import { getConfig } from '@/lib/server/envConf';
export const metadata = {
  title: 'Error de autenticación',
};

enum AuthError {
  Configuration = "Configuration",
  AccessDenied = "AccessDenied",
  Verification = "Verification",
  Default = "Default"
}
type SearchParams = Promise<{ [key: string]: string  | undefined }>

const errorMap = {
  Configuration: {
    message:
      'Ha ocurrido un problema con la configuración interna del servidor, por favor, comunícalo a soporte',
    icon: <LucideCog size={50} />,
  },
  AccessDenied: {
    message:
      'No tienes permiso para acceder a este sistema, comunícate con tu administrador',
    icon: <LucideTicketX size={50}/>,
  },
  Verification: {
    message: 'This is unimplemented and unused, if seen contact support',
    icon: <LucideShieldQuestion size={50}/>
  },
  Default: {
    message: 'Ha ocurrido un error al momento de autorizar el acceso. Si el problema persiste, comunícate con soporte',
    icon: <LucideCloudAlert size={50}/>
  }
};
export default async function AuthErrorPage({
  searchParams,
}: {searchParams: SearchParams}) {
  const params = await searchParams
  const {message, icon} = errorMap[(params.error as AuthError) ?? AuthError.Default] ?? errorMap.Default
  return (
    <div className="flex flex-col gap-1 items-center w-screen h-screen">
      <SignInHeader className=""/>
      <Card className="w-2xl mt-auto mb-auto">
        <CardHeader>
          <CardTitle className="text-center text-3xl">Error de autenticación</CardTitle>
        </CardHeader>
        <CardContent className='flex flex-col gap-3 items-center'>
          {
            icon
          }
          {
            message
          }
          <Button onClick={async ()=>{
            "use server"
            //Session is null due to the denied access, so is impossible to close the keycloak session from here...
            const keycloakLogoutUrl = new URL(
              `${getConfig().AUTH_KEYCLOAK_ISSUER}/protocol/openid-connect/logout`
            );
            keycloakLogoutUrl.searchParams.set("post_logout_redirect_uri", getConfig().AUTH_URL);
            keycloakLogoutUrl.searchParams.set("client_id", getConfig().AUTH_KEYCLOAK_ID);
            redirect(keycloakLogoutUrl.toString())
          }} className='cursor-pointer'>
            Cerrar sesión <LucideLogOut/>
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
