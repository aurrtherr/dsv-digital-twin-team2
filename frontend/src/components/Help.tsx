import { useEffect, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import { Status } from './common';

// The ? menu (UX fix 12): the three tours, what each status means, what Late means, and the keyboard keys.
// Moved here from App.tsx; the Replay the week note stays.

export function Help({ onClose, onTour }: { onClose: () => void; onTour: (kind: 'short' | 'full' | 'screen' | 'all') => void }) {
  const { t } = useTranslation();
  const first = useRef<HTMLButtonElement>(null);
  useEffect(() => { first.current?.focus({ preventScroll: true }); }, []);
  useEffect(() => {
    const kd = (e: KeyboardEvent) => { if (e.key === 'Escape' && !document.querySelector('dialog[open]')) onClose(); };
    window.addEventListener('keydown', kd);
    return () => window.removeEventListener('keydown', kd);
  }, [onClose]);
  return (
    <div className="help-panel" id="help-panel" role="region" aria-label={t('nav.help.label')}>
      <h2>{t('nav.help.toursH')}</h2>
      <div className="help-tours">
        <button ref={first} type="button" className="btn sm" onClick={() => onTour('short')}>{t('nav.help.short')}</button>
        <button type="button" className="btn sm" onClick={() => onTour('full')}>{t('nav.help.full')}</button>
        <button type="button" className="btn sm" onClick={() => onTour('all')}>{t('nav.help.all')}</button>
        <button type="button" className="btn sm" onClick={() => onTour('screen')}>{t('nav.help.screen')}</button>
      </div>
      <details>
        <summary>{t('nav.help.statusH')}</summary>
        <ul className="help-st">
          {(['act', 'soon', 'ok', 'info'] as const).map(k => <li key={k}><Status s={k}>{t(`common.st.${k}`)}</Status> {t(`nav.help.st.${k}`)}</li>)}
        </ul>
      </details>
      <details>
        <summary>{t('nav.help.lateH')}</summary>
        <p>{t('common.glossary.late.def')} {t('nav.help.late')}</p>
      </details>
      <details>
        <summary>{t('nav.help.keysTitle')}</summary>
        <p><b>{t('nav.help.keysH')}</b> {t('nav.help.keys')}</p>
        <p><b>{t('nav.help.tourKeysH')}</b> {t('nav.help.tourKeys')}</p>
      </details>
      <h2>{t('nav.replay')}</h2>
      <p>{t('nav.help.p1a')} <b>{t('nav.replay')}</b> {t('nav.help.p1b')}</p>
      <button type="button" className="btn sm" onClick={onClose}>{t('common.close')}</button>
    </div>
  );
}
