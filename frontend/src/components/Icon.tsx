/**
 * Fyodor's icon set: one drawn family (24px grid, a 1.9 stroke: about 8% of the icon, round joins, currentColor), so menus
 * and table markers never fall back to Unicode glyphs. Purely decorative unless given a `label`.
 */
const PATHS = {
  // two crossed blades: start a game, attacking
  swords: "M5 3l9.5 9.5M3 5l2-2M13 14l2 2-2 2-2-2M19 3l-9.5 9.5M21 5l-2-2M11 14l-2 2 2 2 2-2M7 18l-3 3M17 18l3 3",
  // a card turning back: resume
  resume: "M4 12a8 8 0 1 0 2.4-5.7M4 4v4.5h4.5M12 8v4l3 2",
  // a table seen from above with two chairs along each long side: a LAN night, the network's tables (bold, so it reads at 16 px)
  table: "M5.5 8.5h13a1.5 1.5 0 0 1 1.5 1.5v4a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 14v-4a1.5 1.5 0 0 1 1.5-1.5zM7.5 4.5h3M13.5 4.5h3M7.5 19.5h3M13.5 19.5h3",
  // a chair seen from the side: an open seat
  chair: "M7.5 13V5.5a2 2 0 0 1 2-2h5a2 2 0 0 1 2 2V13M6 13h12v2.5H6zM7.5 15.5V21M16.5 15.5V21M7.5 18.5h9",
  // a fanned pair of cards: decks
  cards: "M8.5 3.5h9a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-9a1 1 0 0 1-1-1v-13a1 1 0 0 1 1-1zM5.5 6.5v13a1 1 0 0 0 1 1h9",
  // a crown: commanders, pod stats
  crown: "M3.5 8l4 4 4.5-6.5 4.5 6.5 4-4-1.5 10h-14zM5.5 20.5h13",
  // a cog: settings
  gear: "M12 9a3 3 0 1 1 0 6 3 3 0 0 1 0-6zM12 2.5l1.6 2.7 3.1-.6.6 3.1L20 9.3l-1.4 2.7 1.4 2.7-2.7 1.6-.6 3.1-3.1-.6L12 21.5l-1.6-2.7-3.1.6-.6-3.1L4 14.7l1.4-2.7L4 9.3l2.7-1.6.6-3.1 3.1.6z",
  // an open hand: a Sandbox table (free play, everything moved by hand)
  hand: "M9 14.5V5.5a1.5 1.5 0 0 1 3 0v5M12 10.5V4a1.5 1.5 0 0 1 3 0v6.5M15 10.5V5.5a1.5 1.5 0 0 1 3 0v5M18 10.5V8a1.5 1.5 0 0 1 3 0v6a7 7 0 0 1-7 7h-1.5a6.5 6.5 0 0 1-5-2.4l-3.6-4.4a1.6 1.6 0 0 1 2.4-2.1L9 14.5",
  // a mana gem
  gem: "M12 3l7 9-7 9-7-9zM5 12h14",
  close: "M6 6l12 12M18 6L6 18",
  plus: "M12 5v14M5 12h14",
  minus: "M5 12h14",
  check: "M5 12.5l4.5 4.5L19 7.5",
  // chevrons and a grip: arranging seats in the lobby
  left: "M14.5 5.5L8 12l6.5 6.5",
  right: "M9.5 5.5L16 12l-6.5 6.5",
  down: "M5.5 9.5L12 16l6.5-6.5", // a menu that opens below (the table's Sandbox tag)
  grip: "M9 6.5h.01M15 6.5h.01M9 12h.01M15 12h.01M9 17.5h.01M15 17.5h.01",
  // a quill nib: rename; a tray with an arrow: download; a bin: delete (the Play page's saves)
  pen: "M4.5 19.5l1-4.5L15.5 5a2.1 2.1 0 0 1 3 3l-10 10zM13.5 7l3 3",
  download: "M12 4v11M7.5 10.5L12 15l4.5-4.5M4.5 16.5v3h15v-3",
  trash: "M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 12.5h9l1-12.5M10 10.5v6M14 10.5v6",
  // a folder: the deck shelf's folders
  folder: "M3.5 7.5a2 2 0 0 1 2-2h4l2 2.2h7a2 2 0 0 1 2 2v7.8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z",
  // a practice target, rings and a bullseye: the Sandbox's target dummy
  target: "M12 3.5a8.5 8.5 0 1 1 0 17 8.5 8.5 0 0 1 0-17zM12 8a4 4 0 1 1 0 8 4 4 0 0 1 0-8zM12 11.4v1.2",
  // a small robot head, antenna and eyes: a seat the server plays (a bot), in place of a person's initial
  bot: "M12 3.5v3M7.5 6.5h9a2.5 2.5 0 0 1 2.5 2.5v6.5a2.5 2.5 0 0 1-2.5 2.5h-9A2.5 2.5 0 0 1 5 15.5V9a2.5 2.5 0 0 1 2.5-2.5zM9.5 11.5v1M14.5 11.5v1M9.5 15.5h5M2.5 11v3M21.5 11v3",
  // a padlock: a table with a password
  lock: "M8 11V8a4 4 0 0 1 8 0v3M6 11h12v9.5H6zM12 14.5v2.5",
  // a sun with eight short rays, and a crescent moon: day and night (CR 726)
  sun: "M12 8a4 4 0 1 1 0 8 4 4 0 0 1 0-8zM12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4",
  // a globe, a circle with a meridian and two parallels: shared over the internet
  globe: "M12 3.5a8.5 8.5 0 1 1 0 17 8.5 8.5 0 0 1 0-17zM3.5 12h17M12 3.5c2.4 2.4 3.6 5.2 3.6 8.5s-1.2 6.1-3.6 8.5c-2.4-2.4-3.6-5.2-3.6-8.5S9.6 5.9 12 3.5z",
  moon: "M19.5 14.5A8 8 0 1 1 9.5 4.5a6.5 6.5 0 0 0 10 10z",
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name, size = 18, label, className }: { name: IconName; size?: number; label?: string; className?: string }) {
  return (
    <svg className={`icon ${className ?? ""}`} width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth={1.9} strokeLinecap="round" strokeLinejoin="round" role={label ? "img" : undefined} aria-label={label} aria-hidden={label ? undefined : true}>
      <path d={PATHS[name]} />
    </svg>
  );
}
