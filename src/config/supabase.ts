export const SUPABASE_URL =
  import.meta.env.VITE_SUPABASE_URL || 'https://rppsbhlebbvpdgcuyopa.supabase.co';

export const SUPABASE_PUBLISHABLE_KEY =
  import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY || 'sb_publishable_QV0G8KITj1zHiaQjlDXu-w_Vsegy9r0';

export const SUPABASE_BUCKET =
  import.meta.env.VITE_SUPABASE_BUCKET || 'sir-data';

export function getSupabasePublicDataUrl(fileName: string, cacheBuster?: number): string {
  const ts = cacheBuster ?? Date.now();
  return `${SUPABASE_URL}/storage/v1/object/public/${SUPABASE_BUCKET}/${fileName}?t=${ts}`;
}
