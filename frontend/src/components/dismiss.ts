/** One Escape closes one thing: the open layers (a menu, a dialog, a popover) in the order they opened; only the newest hears the key. */
import { useEffect, useRef, type RefObject } from "react";

const layers: (() => void)[] = [];

export function pushLayer(close: () => void): () => void {
  layers.push(close);
  return () => {
    const at = layers.lastIndexOf(close);
    if (at >= 0) layers.splice(at, 1);
  };
}

/** Closes the newest layer; false when none is open. The layer leaves the list when its owner removes it. */
export function closeTop(): boolean {
  const top = layers[layers.length - 1];
  if (!top) return false;
  top();
  return true;
}

if (typeof window !== "undefined") {
  window.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || !closeTop()) return;
    e.stopImmediatePropagation(); // the layer took this press: nothing under it (the table's cancel key, an older listener) hears it
    e.preventDefault();
  }, true);
}

/** A layer while `open`: Escape closes it when it is the newest one, and with `ref` so does a press outside that element. */
export function useDismiss(open: boolean, close: () => void, ref?: RefObject<HTMLElement | null>): void {
  const latest = useRef(close);
  latest.current = close; // the layer keeps its place in the order however often its owner re-renders
  useEffect(() => {
    if (!open) return;
    const off = pushLayer(() => latest.current());
    if (!ref) return off;
    const onDown = (e: PointerEvent) => {
      if (!ref.current?.contains(e.target as Node)) latest.current();
    };
    window.addEventListener("pointerdown", onDown, true);
    return () => {
      off();
      window.removeEventListener("pointerdown", onDown, true);
    };
  }, [open, ref]);
}
