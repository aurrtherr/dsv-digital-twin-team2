/// <reference types="vite/client" />
// Prototype log-in: pick a role (no sign-in). Choosing a card opens that role's view.
import { useTranslation } from 'react-i18next';
import { LANGS } from '../i18n';
import { StatusIcon } from './common';

export interface User { name: string; role: string }

const MARK_L = new URL('../assets/brand/logo/dymos-mark-light.svg', import.meta.url).href;
const MARK_D = new URL('../assets/brand/logo/dymos-mark-dark.svg', import.meta.url).href;
const PEOPLE = import.meta.glob('../assets/brand/people/*.png', { eager: true, query: '?url', import: 'default' }) as Record<string, string>;

// Role key (engine.ROLES) and image file; name, description and alt text are in the language files (login.roles.<key>)
const ROLES: [string, string][] = [
  ['in', 'inbound-supervisor'], ['out', 'outbound-supervisor'], ['plan', 'planner'], ['mgr', 'operations-manager'], ['dq', 'data-owner'],
];
const IMG: Record<string, string | undefined> = Object.fromEntries(ROLES.map(r => [r[0], PEOPLE[`../assets/brand/people/${r[1]}.png`]]));

const CSS = `
main.lg{position:relative;min-height:100vh;background:var(--canvas);color:var(--text);font-family:var(--font-body);padding:56px 16px 32px;display:flex;flex-direction:row;justify-content:center;align-items:flex-start;gap:0}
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
.lg-lang{position:absolute;top:16px;right:16px;display:flex;gap:4px;align-items:center;font-size:var(--fs-sm);color:var(--text-2)}
.lg-lang button{font:inherit;background:none;border:1px solid var(--border);border-radius:var(--r-pill);padding:4px 12px;color:var(--text);cursor:pointer}
.lg-lang button[aria-pressed="true"]{border-color:var(--primary);color:var(--primary);font-weight:600}
@media (max-width:1100px){.lg-roles{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media (max-width:800px){main.lg{padding-top:40px}.lg-h{margin-top:40px}.lg-roles{grid-template-columns:minmax(0,1fr);max-width:400px}}
`;

/** last = the role chosen last time on this browser; its card shows a check. lang/onLang: the small language switch (UX fix 16). */
export function Login({ onLogin, last, lang, onLang }: { onLogin: (u: User) => void; last?: string; lang: string; onLang: (l: string) => void }) {
  const { t } = useTranslation();
  return (
    <main className="lg">
      <style>{CSS}</style>
      <div className="lg-lang" role="group" aria-label={t('login.language')}>
        {LANGS.map(([k, n]) => <button key={k} type="button" lang={k === 'zh' ? 'zh-CN' : 'en'} aria-pressed={lang === k} onClick={() => onLang(k)}>{n}</button>)}
      </div>
      <div className="lg-in">
        <div className="lg-brand">
          <img className="only-light" src={MARK_L} alt="" /><img className="only-dark" src={MARK_D} alt="" />
          <h1>Dymos</h1>
        </div>
        <p className="lg-tag">{t('login.tag')}</p>
        <p className="lg-about">{t('login.about')}</p>
        <h2 className="lg-h" id="lg-roles-h">{t('login.select')}</h2>
        <p className="lg-sub">{t('login.sub')}</p>
        <ul className="lg-roles" aria-labelledby="lg-roles-h">
          {ROLES.map(([k]) => (
            <li key={k}>
              <button type="button" className="lg-role" aria-pressed={last === k} onClick={() => onLogin({ name: t(`login.roles.${k}.name`, { lng: 'en' }), role: k })}>
                {IMG[k] && <img className="lg-photo" src={IMG[k]} alt={t(`login.roles.${k}.alt`)} width={200} height={133} />}
                <span className="lg-role-txt">
                  <span className="lg-role-name">{t(`login.roles.${k}.name`)}</span>
                  <span className="lg-role-desc">{t(`login.roles.${k}.desc`)}</span>
                  {last === k && <span className="lg-sel"><StatusIcon s="ok" /> {t('login.last')}</span>}
                </span>
              </button>
            </li>
          ))}
        </ul>
        <p className="lg-foot">{t('login.foot')}</p>
      </div>
    </main>
  );
}
