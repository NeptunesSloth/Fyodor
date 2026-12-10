import { useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent as KeyEvent } from "react";
import { create } from "zustand";
import { ManaText } from "../cards/ManaText";
import { useDismiss } from "./dismiss";

/** An activated ability shown as cost + effect (symbols drawn, effect never cut off), with why it is greyed out. */
export interface AbilityRow { cost: string; effect: string; why?: string }

export type MenuItem =
  | { label: string; onClick?: () => void; submenu?: MenuItem[]; danger?: boolean; disabled?: boolean; hint?: string;
      ability?: AbilityRow; section?: string; testid?: string; kbd?: string }
  | "separator";

/** The enabled ability rows, in order: keys 1–9 activate them while the menu is open. */
const abilityKeys = (items: MenuItem[]) => items.filter((i): i is Exclude<MenuItem, "separator"> => i !== "separator" && !!i.ability && !i.disabled);

/** The row `key` moves to from row `index` (-1: none yet): separators and disabled rows are skipped, the ends wrap; -1 when no row is enabled. */
export function nextRow(rows: MenuItem[], index: number, key: "ArrowDown" | "ArrowUp"): number {
  const step = key === "ArrowDown" ? 1 : -1;
  const n = rows.length;
  for (let k = 1; k <= n; k++) {
    const i = (((index < 0 && step < 0 ? 0 : index) + step * k) % n + n) % n;
    const row = rows[i];
    if (row && row !== "separator" && !row.disabled) return i;
  }
  return -1;
}

interface OpenMenu { x: number; y: number; title?: string | undefined; items: MenuItem[]; keyboard: boolean; opener: Element | null }
interface MenuState {
  menu: OpenMenu | null;
  open: (menu: OpenMenu) => void;
  close: () => void;
}

export const useMenu = create<MenuState>((set, get) => ({
  menu: null,
  open: (menu) => set({ menu }),
  close: () => {
    const opener = get().menu?.opener;
    const active = document.activeElement;
    // focus goes back where the menu came from, unless it already moved on (a click elsewhere)
    const back = !active || active === document.body || !!active.closest(".ctx-menu");
    set({ menu: null });
    if (back && opener instanceof HTMLElement) opener.focus({ preventScroll: true });
  },
}));

/** Where a menu opens: at a pointer, or `below` an element (its bottom left plus 4px). detail 0 is a click from the keyboard. */
type MenuAt = { clientX: number; clientY: number; detail?: number; type?: string; currentTarget?: unknown } | { below: Element; detail?: number };

export const openMenu = (at: MenuAt, items: MenuItem[], title?: string) => {
  const keyboard = at.detail === 0 && (!("type" in at) || at.type === "click"); // (a right click's contextmenu event has detail 0 too)
  // a button pressed from the keyboard has no pointer to open at: the menu opens below the button
  const below = "below" in at ? at.below : keyboard && at.currentTarget instanceof Element ? at.currentTarget : null;
  const r = below?.getBoundingClientRect();
  const x = r ? r.left : "clientX" in at ? at.clientX : 0;
  const y = r ? r.bottom + 4 : "clientY" in at ? at.clientY : 0;
  useMenu.getState().open({ x, y, items, title, keyboard, opener: typeof document === "undefined" ? null : document.activeElement });
};

/** The first enabled row button in a menu's row list. */
const focusFirst = (list: HTMLElement | null, items: MenuItem[]) => {
  const i = nextRow(items, -1, "ArrowDown");
  if (list && i >= 0) list.children[i]?.querySelector("button")?.focus();
};

export function ContextMenuHost() {
  const menu = useMenu((s) => s.menu);
  const close = useMenu((s) => s.close);
  useEffect(() => {
    if (!menu) return;
    const onKey = (e: KeyboardEvent) => {
      if (/^[1-9]$/.test(e.key) && !e.ctrlKey && !e.metaKey && !e.altKey) {
        const item = abilityKeys(menu.items)[Number(e.key) - 1];
        if (!item) return;
        e.preventDefault();
        e.stopPropagation();
        close();
        item.onClick?.();
      }
    };
    const onDown = (e: PointerEvent) => {
      if (!(e.target as HTMLElement).closest(".ctx-menu")) close();
    };
    window.addEventListener("keydown", onKey, true);
    window.addEventListener("pointerdown", onDown, true);
    window.addEventListener("blur", close);
    return () => {
      window.removeEventListener("keydown", onKey, true);
      window.removeEventListener("pointerdown", onDown, true);
      window.removeEventListener("blur", close);
    };
  }, [menu, close]);
  useDismiss(!!menu, close); // Escape closes the menu, and only the menu (not a dialog under it)
  if (!menu) return null;
  return <MenuPanel x={menu.x} y={menu.y} items={menu.items} title={menu.title} keyboard={menu.keyboard} onDone={close} />;
}

/**
 * A menu's rows, and beside them the submenu of the row that is open. The submenu is a child of the menu, not of its
 * row: a long submenu scrolls its row list, and a box that scrolls clips whatever is drawn inside it.
 */
function Rows({ items, onDone, keyboard }: { items: MenuItem[]; onDone: () => void; keyboard: boolean }) {
  const list = useRef<HTMLDivElement>(null);
  const [openSub, setOpenSub] = useState<{ i: number; top: number; keyboard?: boolean } | null>(null);
  useEffect(() => {
    if (keyboard) focusFirst(list.current, items);
  }, [keyboard, items]);
  const rowAt = (el: EventTarget) => [...(list.current?.children ?? [])].findIndex((c) => c.contains(el as Node));
  const onKey = (e: KeyEvent) => {
    const i = rowAt(e.target);
    const item = items[i];
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      const to = nextRow(items, i, e.key);
      if (to >= 0) list.current?.children[to]?.querySelector("button")?.focus();
    } else if (e.key === "ArrowRight" && item && item !== "separator" && item.submenu && !item.disabled) {
      setOpenSub({ i, top: topOf(i), keyboard: true });
    } else return;
    e.preventDefault();
    e.stopPropagation(); // (the 3D table pans on arrow keys)
  };
  const closeSub = (e: KeyEvent) => {
    if (e.key !== "ArrowLeft" || !openSub) return;
    e.preventDefault();
    e.stopPropagation();
    list.current?.children[openSub.i]?.querySelector("button")?.focus();
    setOpenSub(null);
  };
  const keyed = abilityKeys(items);
  // how far down its menu row `i` is: its place in the row list (one element per item), less what a long list is scrolled by
  const topOf = (i: number) => (list.current ? (list.current.children[i] as HTMLElement).offsetTop - list.current.scrollTop : 0);
  const opened = openSub && items[openSub.i];
  return (
    <>
      {/* a submenu closes when its row is scrolled from beside it (not for a scroll that came before the row was opened) */}
      <div className="ctx-rows" ref={list} onKeyDown={onKey} onScroll={() => openSub && topOf(openSub.i) !== openSub.top && setOpenSub(null)}>
        {items.map((item, i) => {
          if (item === "separator") return <div key={i} className="ctx-sep" />;
          const prev = items[i - 1];
          const heading = item.section && (prev === undefined || prev === "separator" || prev.section !== item.section) ? item.section : null;
          const key = keyed.indexOf(item);
          return (
            <div key={i} className={`ctx-item-wrap ${openSub?.i === i ? "ctx-open" : ""}`} onPointerEnter={() => setOpenSub(item.submenu ? { i, top: topOf(i) } : null)}>
              {heading && <div className="ctx-section">{heading}</div>}
              <button
                data-testid={item.testid}
                aria-haspopup={item.submenu ? "menu" : undefined}
                aria-expanded={item.submenu ? openSub?.i === i : undefined}
                className={`ctx-item ${item.danger ? "danger" : ""} ${item.ability ? "ctx-ability" : ""}`}
                disabled={item.disabled}
                aria-label={item.ability ? item.label : undefined}
                title={item.ability && item.disabled && item.ability.why ? item.ability.why : undefined}
                onClick={(e) => {
                  if (item.submenu) {
                    setOpenSub({ i, top: topOf(i), keyboard: e.detail === 0 });
                    return;
                  }
                  onDone();
                  item.onClick?.();
                }}
              >
                {item.ability ? (
                  <>
                    <span className="ctx-ab-cost"><ManaText text={item.ability.cost} /></span>
                    <span className="ctx-ab-effect">
                      <ManaText text={item.ability.effect} />
                      {item.disabled && item.ability.why && <span className="ctx-ab-why">{item.ability.why}</span>}
                    </span>
                    {key >= 0 && key < 9 && <kbd className="ctx-key" aria-hidden>{key + 1}</kbd>}
                  </>
                ) : (
                  <>
                    <span><ManaText text={item.label} /></span>
                    {item.hint && <span className="ctx-hint">{item.hint}</span>}
                    {item.kbd && <kbd className="ctx-key">{item.kbd}</kbd>}
                    {item.submenu && <span className="ctx-arrow">›</span>}
                  </>
                )}
              </button>
            </div>
          );
        })}
      </div>
      {opened && opened !== "separator" && opened.submenu && <SubMenu key={openSub.i} items={opened.submenu} top={openSub.top} keyboard={!!openSub.keyboard} onDone={onDone} onKeyDown={closeSub} />}
    </>
  );
}

function MenuPanel({ x, y, items, title, keyboard, onDone }: { x: number; y: number; items: MenuItem[]; title?: string | undefined; keyboard: boolean; onDone: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState({ left: x, top: y });
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    // its laid-out size (offset*, not the bounding box: the opening animation scales it down for a frame)
    const r = { width: el.offsetWidth, height: el.offsetHeight };
    setPos({
      left: Math.max(4, Math.min(x, window.innerWidth - r.width - 4)),
      top: Math.max(4, Math.min(y, window.innerHeight - r.height - 4)),
    });
  }, [x, y, items]);
  return (
    <div className="ctx-menu" ref={ref} style={pos} onContextMenu={(e) => e.preventDefault()}>
      {title && <div className="ctx-title">{title}</div>}
      <Rows items={items} onDone={onDone} keyboard={keyboard} />
    </div>
  );
}

/** A submenu beside its row, `top` down its parent menu: on the other side when the window ends, moved up when it would run off the bottom. */
function SubMenu({ items, top, keyboard, onDone, onKeyDown }: { items: MenuItem[]; top: number; keyboard: boolean; onDone: () => void; onKeyDown: (e: KeyEvent) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const [flip, setFlip] = useState({ x: false, y: 0 });
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const r = el.getBoundingClientRect(); // (its top-left corner; the size from layout, in case anything is scaling it)
    setFlip({ x: r.left + el.offsetWidth > window.innerWidth - 4, y: Math.min(0, window.innerHeight - (r.top + el.offsetHeight) - 4) });
  }, [items]);
  return (
    <div ref={ref} className={`ctx-menu ctx-sub ${flip.x ? "ctx-flip" : ""}`} style={{ top: top + flip.y }} onKeyDown={onKeyDown}>
      <Rows items={items} onDone={onDone} keyboard={keyboard} />
    </div>
  );
}
