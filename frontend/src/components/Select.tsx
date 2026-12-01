// One dropdown for the whole app (UI fix: shared dropdown style). A native <select> underneath, so the keyboard,
// screen readers and phones keep their usual behaviour; only the closed control is styled (.sel in styles.css),
// with the design tokens and our own chevron. An optional label sits above it in the muted label style, linked by id.
import { useId, type ReactNode, type SelectHTMLAttributes } from 'react';
import { Icon } from './common';

type Props = SelectHTMLAttributes<HTMLSelectElement> & {
  /** Label shown above the control; leave it out when the label is elsewhere (then pass id and use htmlFor there). */
  label?: ReactNode;
  /** Class for the outer wrapper (label + control), e.g. to set its width in a row. */
  wrap?: string;
};

export function Select({ label, wrap, id, className, children, ...rest }: Props) {
  const auto = useId();
  const sid = id ?? `sel${auto.replace(/:/g, '')}`;
  const control = (
    <span className={`sel${className ? ` ${className}` : ''}`}>
      <select id={sid} {...rest}>{children}</select>
      <Icon n="chevron-down" size={16} />
    </span>
  );
  if (label == null) return control;
  return (
    <span className={`fld${wrap ? ` ${wrap}` : ''}`}>
      <label className="fld-lab" htmlFor={sid}>{label}</label>
      {control}
    </span>
  );
}
