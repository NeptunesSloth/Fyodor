/**
 * Controls that travel with a card (Tabletop Simulator's card-attached buttons): the selection toolbar sits just above
 * the card it acts on, with a notch pointing at it, and flips below when there's no room above. The 2D table places it
 * from the card's DOM box; the 3D table calls `placeAnchored` from its frame loop (the camera can move every frame).
 */
export interface ClientBox { left: number; top: number; right: number; bottom: number }

/** The one anchored toolbar and the card it belongs to (set by SelectionBar, read by the 3D frame loop). */
export const selectionAnchor: { node: HTMLElement | null; card: string | null } = { node: null, card: null };

const GAP = 10;
const TOP_CHROME = 52; // the top bar
/** Fixed controls the toolbar must never cover (it tries the other side of its card first). */
const OBSTACLES = ".turn-dial-wrap, .response-bar, .rules-stack-wrap, .stack-widget.open, .t3d-cams";

let obstacles: ClientBox[] = [];
let measuredAt = 0;
function fixedControls(): ClientBox[] {
  const now = performance.now();
  if (now - measuredAt > 250) { // the 3D table calls this every frame: measure a few times a second, not 60
    obstacles = [...document.querySelectorAll(OBSTACLES)].map((n) => n.getBoundingClientRect());
    measuredAt = now;
  }
  return obstacles;
}
const overlaps = (a: ClientBox, b: ClientBox) => a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;

/** `avoid`: more boxes it should keep off (the 3D table's stack cards and seat chips, which no DOM selector finds). */
export function placeAnchored(node: HTMLElement, box: ClientBox | null, avoid: ClientBox[] = []): void {
  // off screen (the 3D camera turned away): hide rather than point at nothing from the edge
  if (!box || box.right < 0 || box.bottom < TOP_CHROME || box.left > window.innerWidth || box.top > window.innerHeight) {
    node.style.visibility = "hidden";
    return;
  }
  const w = node.offsetWidth;
  const spot = anchorSpot(box, w, node.offsetHeight, [...fixedControls(), ...avoid], window.innerWidth, window.innerHeight);
  const cx = (box.left + box.right) / 2;
  node.style.transform = `translate(${Math.round(spot.x)}px, ${Math.round(spot.y)}px)`;
  node.style.setProperty("--notch-x", `${Math.round(Math.max(NOTCH, Math.min(w - NOTCH, cx - spot.x)))}px`);
  node.dataset.side = spot.below ? "below" : "above";
  node.style.visibility = "visible";
}

/** How far in from the toolbar's ends its notch may point (px). */
const NOTCH = 14;

/**
 * Where the toolbar (`w` x `h`) goes for a card at `box` in a `vw` x `vh` window: above it, centred; else above it, slid
 * left or right just clear of what is in the way (while the notch still reaches the card); else below it; and above
 * it, as before, when nothing fits.
 */
export function anchorSpot(box: ClientBox, w: number, h: number, obstacles: ClientBox[], vw: number, vh: number): { x: number; y: number; below: boolean } {
  const cx = (box.left + box.right) / 2;
  const inX = (x: number) => Math.max(8, Math.min(vw - w - 8, x));
  const x = inX(cx - w / 2);
  const fit = (top: number) => Math.max(TOP_CHROME, Math.min(vh - h - 8, top));
  const bar = (left: number, top: number) => ({ left, top, right: left + w, bottom: top + h });
  const clear = (left: number, top: number) => !obstacles.some((o) => overlaps(bar(left, top), o));
  const above = fit(box.top - h - GAP);
  const under = fit(box.bottom + GAP);
  const roomAbove = box.top - h - GAP >= TOP_CHROME;
  if (roomAbove && clear(x, above)) return { x, y: above, below: false };
  if (roomAbove) {
    // slid just clear of each box in its way, nearest first
    const slides = obstacles.filter((o) => overlaps(bar(x, above), o)).flatMap((o) => [o.left - w - 1, o.right + 1])
      .filter((l) => l === inX(l) && cx >= l + NOTCH && cx <= l + w - NOTCH && clear(l, above))
      .sort((a, b) => Math.abs(a - x) - Math.abs(b - x));
    if (slides.length) return { x: slides[0]!, y: above, below: false };
  }
  const below = !roomAbove || clear(x, under);
  return { x, y: below ? under : above, below };
}

/** The 2D table: the card's box straight from the DOM. */
export function domBoxOf(cardId: string): ClientBox | null {
  const el = document.querySelector(`.battlefield [data-card-id="${CSS.escape(cardId)}"]`);
  if (!el) return null;
  const r = el.getBoundingClientRect();
  return { left: r.left, top: r.top, right: r.right, bottom: r.bottom };
}
