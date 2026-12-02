// UX fix 14b: one way to show a projection everywhere. "Projected <what>: about 1,927 (1,696–2,158)", and the
// method in the shared hover box (hover, tap or keyboard focus). After the target time it reads "Result: …".
import type { Projection } from '../types';
import { useHoverTip } from './charts';

export function Proj({ p, className }: { p: Projection; className?: string }) {
  const tp = useHoverTip({ head: p.label, rows: [{ name: p.done ? 'Result' : p.fallback ? 'Usual' : 'Projected', val: p.text }], note: p.method });
  return (
    <span className={`proj${className ? ` ${className}` : ''}`} tabIndex={0} {...tp.props}
      aria-label={`${p.label}: ${p.text}. ${p.method}`}>
      {p.label}: <b className="num">{p.text}</b> <span className="proj-i" aria-hidden="true">ⓘ</span>{tp.box}
    </span>
  );
}
