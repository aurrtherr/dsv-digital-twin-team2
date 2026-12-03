import { useEffect, useState } from 'react';
import manifest from '../assets/brand/mascot/tour/manifest.json';

// UX fix 12: Pallet Pal for one tour step. Plays the step's WebP once, then holds its last frame (the PNG) after the
// animation's own length and never later than 5 s; with reduced motion turned on, only the still PNG shows.

const DIR = '../assets/brand/mascot/tour/';
const FILES = import.meta.glob('../assets/brand/mascot/tour/pp_*.{webp,png}', { query: '?url', import: 'default', eager: true }) as Record<string, string>;
type Anim = { name: string; durationSec: number; plays: number; files: Record<'light' | 'dark', { webp: string; png: string }> };
const ANIMS = new Map((manifest.animations as Anim[]).map(a => [a.name, a]));
export const MAX_PLAY_MS = 5000;

const reduced = () => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
export function useReducedMotion() {
  const [r, setR] = useState(reduced);
  useEffect(() => {
    const m = matchMedia('(prefers-reduced-motion: reduce)');
    const on = () => setR(m.matches);
    m.addEventListener('change', on);
    return () => m.removeEventListener('change', on);
  }, []);
  return r;
}

export function mascotUrls(name: string, dark: boolean) {
  const a = ANIMS.get(name) || ANIMS.get('idle_wait')!;
  const f = a.files[dark ? 'dark' : 'light'];
  return { webp: FILES[DIR + f.webp], png: FILES[DIR + f.png], ms: Math.min(MAX_PLAY_MS, Math.round(a.durationSec * a.plays * 1000)) };
}
export const hasAnim = (name: string) => ANIMS.has(name);

// Each showing gets its own copy of the WebP (a blob URL), so an animation seen before plays again from the start.
const blobs = new Map<string, Promise<Blob | null>>();
const getBlob = (url: string) => {
  let p = blobs.get(url);
  if (!p) { p = fetch(url).then(r => (r.ok ? r.blob() : null)).catch(() => null); blobs.set(url, p); }
  return p;
};
export const preloadMascots = (names: string[], dark: boolean) => { if (!reduced()) names.forEach(n => getBlob(mascotUrls(n, dark).webp)); };

export function Mascot({ name, dark, size = 120, className = '' }: { name: string; dark: boolean; size?: number; className?: string }) {
  const still = useReducedMotion();
  const { webp, png, ms } = mascotUrls(name, dark);
  const [src, setSrc] = useState<string | null>(still ? png : null);
  const [held, setHeld] = useState(still);
  useEffect(() => {
    if (still) { setSrc(png); setHeld(true); return; }
    let live = true, url = '', tm = 0;
    setHeld(false); setSrc(null);
    getBlob(webp).then(b => {
      if (!live) return;
      url = b ? URL.createObjectURL(b) : webp;
      setSrc(url);
      tm = window.setTimeout(() => { if (live) { setSrc(png); setHeld(true); } }, ms);   // hold the last frame
    });
    return () => { live = false; window.clearTimeout(tm); if (url.startsWith('blob:')) URL.revokeObjectURL(url); };
  }, [name, dark, still]);
  return (
    <span className={`mascot ${className}`} style={{ width: size, height: size }} aria-hidden="true">
      {src && <img src={src} width={size} height={size} alt="" data-anim={name} data-held={held ? '1' : '0'} draggable={false} />}
    </span>
  );
}
