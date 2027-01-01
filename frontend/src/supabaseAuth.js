const SUPABASE_URL=(import.meta.env.VITE_SUPABASE_URL||'').replace(/\/$/,'');
const SUPABASE_ANON_KEY=import.meta.env.VITE_SUPABASE_ANON_KEY||'';

export function readAuthSession(){
 try{return JSON.parse(sessionStorage.getItem('orka_supabase_session')||'null')}catch{return null}
}
export function saveAuthSession(session){
 if(session)sessionStorage.setItem('orka_supabase_session',JSON.stringify(session));
 else sessionStorage.removeItem('orka_supabase_session');
}
export async function supabaseAuth(path,body){
 if(!SUPABASE_URL||!SUPABASE_ANON_KEY)throw Error('Supabase is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY in Vercel.');
 const response=await fetch(SUPABASE_URL+'/auth/v1/'+path,{method:'POST',headers:{'Content-Type':'application/json',apikey:SUPABASE_ANON_KEY},body:JSON.stringify(body)});
 const data=await response.json();
 if(!response.ok)throw Error(data.msg||data.message||data.error_description||'Supabase authentication failed.');
 return data;
}
export async function currentAccessToken(){
 let session=readAuthSession();
 if(!session?.access_token)return null;
 if(session.expires_at&&session.expires_at>Date.now()/1000+60)return session.access_token;
 if(!session.refresh_token)return null;
 try{
  const next=await supabaseAuth('token?grant_type=refresh_token',{refresh_token:session.refresh_token});
  next.expires_at=Date.now()/1000+(next.expires_in||3600);
  saveAuthSession(next);
  return next.access_token;
 }catch{saveAuthSession(null);return null}
}
