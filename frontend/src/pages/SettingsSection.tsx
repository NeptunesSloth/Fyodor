import { useId, type ReactNode } from "react";
import { sectionById } from "./settingsBits";

/** One section of the Settings page: a short heading and its one-line explanation (settingsBits.SETTINGS_SECTIONS), then its rows. */
export function SettingsSection({ id, children, testId, className }: { id: string; children: ReactNode; testId?: string; className?: string }) {
  const s = sectionById(id);
  return (
    <section id={id} className={`st-section ${className ?? ""}`} data-testid={testId} aria-labelledby={`${id}-title`}>
      <header className="st-head">
        <h2 id={`${id}-title`}>{s.title}</h2>
        <p>{s.blurb}</p>
      </header>
      {children}
    </section>
  );
}

/**
 * One setting: its name and a short line on what it does, the control on the right (under it on a phone).
 * The control gets the row's id (its label) and the hint's id (its description).
 */
export function Row({ title, hint, control, className }: {
  title: ReactNode; hint?: ReactNode; className?: string;
  control: (id: string, hintId: string | undefined) => ReactNode;
}) {
  const id = useId();
  const hintId = hint ? `${id}-hint` : undefined;
  return (
    <div className={`st-row ${className ?? ""}`}>
      <div className="st-text">
        <label htmlFor={id}>{title}</label>
        {hint && <p id={hintId}>{hint}</p>}
      </div>
      <div className="st-ctl">{control(id, hintId)}</div>
    </div>
  );
}

/** An on/off setting: a checkbox drawn as a brass switch (screen readers hear a switch). */
export function Switch({ id, hintId, checked, onChange, testId }: { id: string; hintId?: string | undefined; checked: boolean; onChange: (on: boolean) => void; testId?: string | undefined }) {
  return (
    <span className="st-switch">
      <input id={id} type="checkbox" role="switch" checked={checked} aria-describedby={hintId} data-testid={testId}
        onChange={(e) => onChange(e.target.checked)} />
      <i aria-hidden />
    </span>
  );
}

export function ToggleRow({ title, hint, checked, onChange, testId }: { title: ReactNode; hint?: ReactNode; checked: boolean; onChange: (on: boolean) => void; testId?: string }) {
  return <Row className="st-toggle" title={title} hint={hint} control={(id, hintId) => <Switch id={id} hintId={hintId} checked={checked} onChange={onChange} testId={testId} />} />;
}
