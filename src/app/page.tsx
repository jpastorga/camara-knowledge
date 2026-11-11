import { redirect } from 'next/navigation';
import { serverClient } from '@/lib/supabase/server';
import Workspace from '@/components/workspace';
export const dynamic = 'force-dynamic';
export default async function Home() {
  if (!process.env.NEXT_PUBLIC_SUPABASE_URL || !process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY) redirect('/login');
  const db = await serverClient();
  const { data: { user } } = await db.auth.getUser();
  if (!user) redirect('/login');
  return <Workspace email={user.email ?? ''} />;
}
