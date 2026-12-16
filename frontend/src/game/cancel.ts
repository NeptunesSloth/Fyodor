/** What one press of the cancel key (Esc) undoes at the table, after the open menus, dialogs and popovers have closed. */
export type CancelStep = "clear" | "leave-look" | "close-log" | "none";

export function cancelStep(s: { selection: boolean; browser: boolean; look: boolean; focus: boolean; logOpen: boolean }): CancelStep {
  if (s.selection || s.browser || s.look) return "clear";
  if (s.focus) return "leave-look";
  return s.logOpen ? "close-log" : "none";
}
