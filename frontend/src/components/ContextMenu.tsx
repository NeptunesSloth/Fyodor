import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { create } from "zustand";
import { ManaText } from "../cards/ManaText";

/** An activated ability shown as cost + effect (symbols drawn, effect never cut off), with why it is greyed out. */
export interface AbilityRow { cost: string; effect: string; why?: string }

export type MenuItem =
  | { label: string; onClick?: () => void; submenu?: MenuItem[]; danger?: boolean; disabled?: boolean; hint?: string;
      ability?: AbilityRow; section?: string }
  | "separator";

/** The enabled ability rows, in order: keys 1–9 activate them while the menu is open. */
const abilityKeys = (items: MenuItem[]) => items.filter((i): i is Exclude<MenuItem, "separator"> => i !== "separator" && !!i.ability && !i.disabled);

interface MenuState {
  menu: { x: number; y: number; title?: string; items: MenuItem[] } | null;
  open: (x: number, y: number, items: MenuItem[], title?: string) => void;
  close: () => void;
}

export const useMenu = create<MenuState>((set) => ({
  menu: null,
  open: (x, y, items, title) => set({ menu: { x, y, items, title } }),
  close: () => set({ menu: null }),
}));

export const openMenu = (e: { clientX: number; clientY: number }, items: MenuItem[], title?: string) =>
  useMenu.getState().open(e.clientX, e.clientY, items, title);

export function ContextMenuHost() {
  const menu = useMenu((s) => s.menu);
  const close = useMenu((s) => s.close);
  useEffect(() => {
    if (!menu) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") close();
      else if (/^[1-9]$/.test(e.key) && !e.ctrlKey && !e.metaKey && !e.altKey) {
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
  if (!menu) return null;
  return <MenuPanel x={menu.x} y={menu.y} items={menu.items} title={menu.title} onDone={close} />;
}

/**
 * A menu's rows, and beside them the submenu of the row that is open. The submenu is a child of the menu, not of its
 * row: a long submenu scrolls its row list, and a box that scrolls clips whatever is drawn inside it.
 */
function Rows({ items, onDone }: { items: MenuItem[]; onDone: () => void }) {
  const list = useRef<HTMLDivElement>(null);
  const [openSub, setOpenSub] = useState<{ i: number; top: number } | null>(null);
  const keyed = abilityKeys(items);
  // how far down its menu row `i` is: its place in the row list (one element per item), less what a long list is scrolled by
  const topOf = (i: number) => (list.current ? (list.current.children[i] as HTMLElement).offsetTop - list.current.scrollTop : 0);
  const opened = openSub && items[openSub.i];
  return (
    <>
      {/* a submenu closes when its row is scrolled from beside it (not for a scroll that came before the row was opened) */}
      <div className="ctx-rows" ref={list} onScroll={() => openSub && topOf(openSub.i) !== openSub.top && setOpenSub(null)}>
        {items.map((item, i) => {
          if (item === "separator") return <div key={i} className="ctx-sep" />;
          const prev = items[i - 1];
          const heading = item.section && (prev === undefined || prev === "separator" || prev.section !== item.section) ? item.section : null;
          const key = keyed.indexOf(item);
          return (
            <div key={i} className={`ctx-item-wrap ${openSub?.i === i ? "ctx-open" : ""}`} onPointerEnter={() => setOpenSub(item.submenu ? { i, top: topOf(i) } : null)}>
              {heading && <div className="ctx-section">{heading}</div>}
              <button
                className={`ctx-item ${item.danger ? "danger" : ""} ${item.ability ? "ctx-ability" : ""}`}
                disabled={item.disabled}
                aria-label={item.ability ? item.label : undefined}
                title={item.ability && item.disabled && item.ability.why ? item.ability.why : undefined}
                onClick={() => {
                  if (item.submenu) {
                    setOpenSub({ i, top: topOf(i) });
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
                    {item.submenu && <span className="ctx-arrow">›</span>}
                  </>
                )}
              </button>
            </div>
          );
        })}
      </div>
      {opened && opened !== "separator" && opened.submenu && <SubMenu key={openSub.i} items={opened.submenu} top={openSub.top} onDone={onDone} />}
    </>
  );
}

function MenuPanel({ x, y, items, title, onDone }: { x: number; y: number; items: MenuItem[]; title?: string | undefined; onDone: () => void }) {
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
      <Rows items={items} onDone={onDone} />
    </div>
  );
}

/** A submenu beside its row, `top` down its parent menu: on the other side when the window ends, moved up when it would run off the bottom. */
function SubMenu({ items, top, onDone }: { items: MenuItem[]; top: number; onDone: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const [flip, setFlip] = useState({ x: false, y: 0 });
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const r = el.getBoundingClientRect(); // (its top-left corner; the size from layout, in case anything is scaling it)
    setFlip({ x: r.left + el.offsetWidth > window.innerWidth - 4, y: Math.min(0, window.innerHeight - (r.top + el.offsetHeight) - 4) });
  }, [items]);
  return (
    <div ref={ref} className={`ctx-menu ctx-sub ${flip.x ? "ctx-flip" : ""}`} style={{ top: top + flip.y }}>
      <Rows items={items} onDone={onDone} />
    </div>
  );
}
