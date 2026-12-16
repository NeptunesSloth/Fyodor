import type { IconName } from "./components/Icon";

export interface Destination { key: string; href: string; label: string; group: "main" | "tools"; icon: IconName; title?: string }

/** Every page under the top bar, in the bar's order. The bar and Home both read this list, so they cannot drift apart. */
export const NAV: Destination[] = [
  { key: "play", href: "#/play", label: "Play", group: "main", icon: "table" },
  { key: "decks", href: "#/decks", label: "Decks", group: "main", icon: "cards" },
  { key: "cards", href: "#/cards", label: "Cards", group: "main", icon: "gem" },
  { key: "stats", href: "#/stats", label: "Pod stats", group: "main", icon: "crown" },
  { key: "teach", href: "#/teach", label: "Teach Fyodor", group: "tools", icon: "hand" },
  { key: "assets", href: "#/assets", label: "Assets", group: "tools", icon: "folder", title: "Sleeves, playmats and table images" },
  { key: "settings", href: "#/settings", label: "Settings", group: "tools", icon: "gear" },
];

/** The browser tab's name for a section: "<page> · Fyodor", and "Fyodor" for Home or an address that is not a page. */
export function pageTitle(section: string): string {
  const d = NAV.find((n) => n.key === section);
  return d ? `${d.label} · Fyodor` : "Fyodor";
}
