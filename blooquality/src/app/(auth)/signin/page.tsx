import 'server-only'
import { signIn, providerMap } from '@/auth';
import { Button } from '@/components/ui/button';
import { AuthError } from 'next-auth';
import { redirect } from 'next/navigation';
import { SignInHeader } from '../components/header';
import { LucideLogIn } from 'lucide-react';
import { Logo } from '@/components/sidebar/logo';
import { Anim } from './anim';
const SIGNIN_ERROR_URL = '/error';

type SearchParams = Promise<{ [key: string]: string | undefined }>

export const metadata = {
  title: 'Iniciar sesión'
}
export default async function SignInPage(props: {
  searchParams: SearchParams
}) {
  // * Avoid nextjs async props warning. REF: https://nextjs.org/docs/messages/sync-dynamic-apis
  const searchParams = await props.searchParams
  return (
    <div className="flex flex-col gap-1 items-center justify-center w-screen h-screen relative">
      
      <div className="flex border-2 border-accent-foreground rounded-2xl shadow-2xl w-[90%] h-[90%] items-center relative py-8 overflow-hidden">
        <SignInHeader className='absolute top-0 pt-4 md:bg-transparent bg-background z-50'/>

        <Anim/>

        <div className="flex flex-col md:max-w-[50%] md:text-left md:items-baseline items-center text-center gap-6 bg-background z-50 md:ml-24 md:mt-22">
          <Logo width={330} className='transition duration-300 w-[clamp(100px,50vw,250px)] h-auto'/>
          <h1 className='text-4xl font-bold pt-5'>Te damos la bienvenida</h1>
          <p className='text-2xl'>Tu plataforma para perfilar, diagnosticar, remediar y enriquecer todos tus datos</p>
          <SignUpForm callbackUrl={searchParams.callbackUrl}/>
        </div>
      </div>

    </div>
  );
}


function SignUpForm({ callbackUrl }: { callbackUrl: string | undefined }) {
  const provider = providerMap[0]
  return (
    <form
      action={async () => {
        'use server';
        try {
          await signIn(provider.id, {
            redirectTo: callbackUrl ?? '',
          });
        } catch (error) {
          if (error instanceof AuthError) {
            return redirect(`${SIGNIN_ERROR_URL}?error=${error.name}`);
          }
          throw error;
        }
      }}
    >
      <Button type="submit" className="cursor-pointer">
        Ingresar <LucideLogIn />
      </Button>
    </form>
  )
}

