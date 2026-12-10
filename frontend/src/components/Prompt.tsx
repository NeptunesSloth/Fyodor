/** Promise-based prompt dialog (number / text / yes or no), replacing window.prompt and window.confirm with a styled modal. */
import { useEffect, useId, useRef, useState } from "react";
import { create } from "zustand";
import { Modal } from "./Modal";

interface PromptRequest {
  title: string;
  label?: string;
  kind: "number" | "text" | "confirm";
  initial: string;
  min?: number;
  max?: number;
  multiline?: boolean;
  password?: boolean;
  /** the action button's words (text and number prompts say OK without it) */
  confirm?: string;
  body?: string;
  danger?: boolean;
  resolve: (value: string | null) => void;
}

const usePrompt = create<{ req: PromptRequest | null; set: (r: PromptRequest | null) => void }>((set) => ({
  req: null,
  set: (req) => set({ req }),
}));

/** Opens a prompt. One still open is answered as cancelled first, so its caller is not left waiting. */
function openPrompt(req: PromptRequest): void {
  answerPrompt(null);
  usePrompt.getState().set(req);
}

export function askNumber(title: string, initial = 1, opts: { min?: number; max?: number; label?: string; confirm?: string } = {}): Promise<number | null> {
  return new Promise((resolve) =>
    openPrompt({
      title,
      kind: "number",
      initial: String(initial),
      ...opts,
      resolve: (v) => {
        const n = v == null ? NaN : Number(v);
        resolve(Number.isFinite(n) ? Math.trunc(n) : null);
      },
    }),
  );
}

export function askText(title: string, initial = "", opts: { label?: string; multiline?: boolean; password?: boolean; confirm?: string } = {}): Promise<string | null> {
  return new Promise((resolve) => openPrompt({ title, kind: "text", initial, ...opts, resolve }));
}

/** A yes or no question. `confirm` names the action ("Close table"); with `danger` the focus starts on Cancel. */
export function askConfirm(title: string, { body, confirm = "Confirm", danger }: { body?: string; confirm?: string; danger?: boolean } = {}): Promise<boolean> {
  return new Promise((resolve) => openPrompt({ title, kind: "confirm", initial: "", body, confirm, danger, resolve: (v) => resolve(v !== null) }));
}

/** Answers the open prompt: what was typed ("" for a yes), or null for Cancel. */
export function answerPrompt(value: string | null): void {
  const { req, set } = usePrompt.getState();
  set(null);
  req?.resolve(value);
}

export function PromptHost() {
  const req = usePrompt((s) => s.req);
  const [value, setValue] = useState("");
  const input = useRef<HTMLInputElement & HTMLTextAreaElement>(null);
  const first = useRef<HTMLButtonElement>(null);
  const bodyId = useId();
  useEffect(() => {
    if (!req) return;
    setValue(req.initial);
    if (req.kind === "confirm") first.current?.focus();
    else setTimeout(() => input.current?.select(), 0);
  }, [req]);
  if (!req) return null;
  if (req.kind === "confirm") {
    return (
      <Modal
        title={req.title}
        describedBy={req.body ? bodyId : undefined}
        onClose={() => answerPrompt(null)}
        footer={
          <>
            <button className="tt-btn" ref={req.danger ? first : undefined} onClick={() => answerPrompt(null)}>Cancel</button>
            <button className={`tt-btn ${req.danger ? "danger" : "brass"}`} ref={req.danger ? undefined : first} data-testid="confirm-yes" onClick={() => answerPrompt("")}>
              {req.confirm}
            </button>
          </>
        }
      >
        {req.body && <p id={bodyId} data-testid="confirm-body" style={{ margin: 0, whiteSpace: "pre-line", overflowWrap: "break-word" }}>{req.body}</p>}
      </Modal>
    );
  }
  return (
    <Modal
      title={req.title}
      onClose={() => answerPrompt(null)}
      footer={
        <>
          <button className="btn" onClick={() => answerPrompt(null)}>Cancel</button>
          <button className="btn primary" onClick={() => answerPrompt(value)}>{req.confirm ?? "OK"}</button>
        </>
      }
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          answerPrompt(value);
        }}
      >
        <label className="field">
          {req.label}
          {req.multiline ? (
            <textarea ref={input} rows={4} value={value} onChange={(e) => setValue(e.target.value)} autoFocus />
          ) : (
            <input
              ref={input}
              autoFocus
              type={req.kind === "number" ? "number" : req.password ? "password" : "text"}
              autoComplete={req.password ? "off" : undefined}
              min={req.min}
              max={req.max}
              value={value}
              onChange={(e) => setValue(e.target.value)}
            />
          )}
        </label>
      </form>
    </Modal>
  );
}
