/// <reference types="vite/client" />
// Prototype log-in: pick a role (no sign-in). Choosing a card opens that role's view.
import { StatusIcon } from './common';

export interface User { name: string; role: string }

const MARK_L = new URL('../assets/brand/logo/dymos-mark-light.svg', import.meta.url).href;
const MARK_D = new URL('../assets/brand/logo/dymos-mark-dark.svg', import.meta.url).href;
const PEOPLE = import.meta.glob('../assets/brand/people/*.png', { eager: true, query: '?url', import: 'default' }) as Record<string, string>;

// Role key (engine.ROLES), name, short description, image file, alt text describing the person
const ROLES: [string, string, string, string, string][] = [
  ['in', 'Inbound supervisor', 'Chase late deliveries', 'inbound-supervisor',
    'Illustration of the inbound supervisor in a navy jacket holding a tablet at an open loading dock'],
  ['out', 'Outbound supervisor', 'Get orders out today', 'outbound-supervisor',
    'Illustration of the outbound supervisor in a navy jacket holding a scanner beside a conveyor of boxes'],
  ['plan', 'Planner', 'Plan packing and pickups', 'planner',
    'Illustration of the planner holding a clipboard in front of a planning board'],
  ['mgr', 'Operations manager', 'Manage staffing and alerts', 'operations-manager',
    'Illustration of the operations manager with grey hair in a navy suit holding a tablet by a window'],
  ['dq', 'Data owner', 'Check suspect records', 'data-owner',
    'Illustration of the data owner in a green cardigan standing next to a desk with a monitor'],
];
const IMG: Record<string, string | undefined> = Object.fromEntries(ROLES.map(r => [r[0], PEOPLE[`../assets/brand/people/${r[3]}.png`]]));

const CSS = `
main.lg{min-height:100vh;background:var(--canvas);color:var(--text);font-family:var(--font-body);padding:56px 16px 32px;display:flex;flex-direction:row;justify-content:center;align-items:flex-start;gap:0}
.lg-in{width:100%;max-width:1200px;display:flex;flex-direction:column;align-items:center;text-align:center}
.lg-brand{display:flex;align-items:center;gap:16px}
.lg-brand img{width:48px;height:48px}
.lg-brand h1{font-family:var(--font-heading);font-weight:700;font-size:var(--fs-3xl);line-height:1;margin:0;color:var(--text)}
.lg-tag{margin:16px 0 0;color:var(--text-2);font-size:var(--fs-md)}
.lg-about{margin:6px 0 0;color:var(--text-2);font-size:var(--fs-sm)}
.lg-h{font-family:var(--font-heading);font-weight:600;font-size:var(--fs-xl);margin:56px 0 8px;color:var(--text)}
.lg-sub{margin:0;color:var(--text-2);font-size:calc(16px * var(--fs-scale))}
.lg-roles{list-style:none;margin:32px 0 0;padding:0;width:100%;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:16px}
.lg-role{width:100%;height:100%;display:flex;flex-direction:column;text-align:left;padding:0;background:var(--surface);color:var(--text);
  border:2px solid var(--border);border-radius:16px;overflow:hidden;cursor:pointer;font:inherit}
.lg-role:hover{border-color:var(--primary)}
.lg-role:focus-visible{border-color:var(--primary);outline:2px solid var(--primary);outline-offset:2px}
.lg-role[aria-pressed="true"]{border-color:var(--primary)}
.lg-photo{display:block;width:100%;aspect-ratio:3/2;object-fit:cover;object-position:right center}
.lg-role-txt{padding:16px;display:flex;flex-direction:column;gap:4px}
.lg-role-name{font-family:var(--font-heading);font-weight:600;font-size:var(--fs-md)}
.lg-role-desc{color:var(--text-2);font-size:var(--fs-sm)}
.lg-sel{display:inline-flex;align-items:center;gap:4px;margin-top:8px;font-size:var(--fs-sm);font-weight:600;color:var(--ok)}
.lg-foot{margin:56px 0 0;color:var(--text-3);font-size:var(--fs-sm)}
@media (max-width:1100px){.lg-roles{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media (max-width:800px){main.lg{padding-top:40px}.lg-h{margin-top:40px}.lg-roles{grid-template-columns:minmax(0,1fr);max-width:400px}}
`;

/** last = the role chosen last time on this browser; its card shows a check. */
export function Login({ onLogin, last }: { onLogin: (u: User) => void; last?: string }) {
  return (
    <main className="lg">
      <style>{CSS}</style>
      <div className="lg-in">
        <div className="lg-brand">
          <img className="only-light" src={MARK_L} alt="" /><img className="only-dark" src={MARK_D} alt="" />
          <h1>Dymos</h1>
        </div>
        <p className="lg-tag">A twin of your warehouse, ready to act on</p>
        <p className="lg-about">A digital twin of one week in a warehouse run by a global logistics provider.</p>
        <h2 className="lg-h" id="lg-roles-h">Select your role</h2>
        <p className="lg-sub">Prototype: pick a role to continue. No sign-in needed.</p>
        <ul className="lg-roles" aria-labelledby="lg-roles-h">
          {ROLES.map(([k, name, desc, , alt]) => (
            <li key={k}>
              <button type="button" className="lg-role" aria-pressed={last === k} onClick={() => onLogin({ name, role: k })}>
                {IMG[k] && <img className="lg-photo" src={IMG[k]} alt={alt} width={200} height={133} />}
                <span className="lg-role-txt">
                  <span className="lg-role-name">{name}</span>
                  <span className="lg-role-desc">{desc}</span>
                  {last === k && <span className="lg-sel"><StatusIcon s="ok" /> Last used</span>}
                </span>
              </button>
            </li>
          ))}
        </ul>
        <p className="lg-foot">Dymos prototype</p>
      </div>
    </main>
  );
}
