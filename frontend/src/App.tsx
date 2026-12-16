import { useEffect, useRef } from "react";
import { toast } from "./components/Toasts";
import { adoptRestoredDecks } from "./services/backups";
import { syncMyDecks } from "./services/games";
import { ContextMenuHost } from "./components/ContextMenu";
import { PromptHost } from "./components/Prompt";
import { Toasts } from "./components/Toasts";
import { useHashRoute } from "./hooks/useHashRoute";
import { useApplyPrefs } from "./state/applyPrefs";
import { NAV, pageTitle, type Destination } from "./nav";
import { AssetManager } from "./pages/AssetManager";
import { CardBrowser } from "./pages/CardBrowser";
import { DeckEditor } from "./pages/DeckEditor";
import { DeckLibrary } from "./pages/DeckLibrary";
import { GamePage } from "./pages/GamePage";
import { Home } from "./pages/Home";
import { PlayPage } from "./pages/PlayPage";
import { PodStatsPage } from "./pages/PodStatsPage";
import { SettingsPanel } from "./pages/SettingsPanel";
import { TeachPage } from "./pages/TeachPage";

export function App() {
  const route = useHashRoute();
  useApplyPrefs();
  useEffect(() => {
    void adoptRestoredDecks().then((n) => { if (n) toast(`Restored ${n} deck${n > 1 ? "s" : ""} to My decks`); syncMyDecks(); });
  }, []);
  const [section, sub] = route.path;
  const lost = !!section && !(section === "game" && sub) && !NAV.some((n) => n.key === section);
  useEffect(() => {
    if (lost) window.location.replace("#/"); // an unknown address goes Home rather than drawing the launcher under the top bar
  }, [lost]);
  useEffect(() => {
    document.title = pageTitle(section ?? "");
  }, [section]);
  // after a page change, focus starts in main unless the page (whose effects ran first) already put it there
  const main = useRef<HTMLElement>(null);
  const first = useRef(true);
  const at = route.path.join("/");
  useEffect(() => {
    if (first.current) { first.current = false; return; }
    if (main.current && !main.current.contains(document.activeElement)) main.current.focus({ preventScroll: true });
  }, [at]);
  if (lost) return null;

  if (section === "game" && sub) {
    return (
      <>
        <GamePage key={sub} id={sub} viewer={route.query.get("viewer")} />
        <Toasts />
        <PromptHost />
        <ContextMenuHost />
      </>
    );
  }

  let page: React.ReactNode;
  switch (section) {
    case "cards":
      page = <CardBrowser />;
      break;
    case "teach":
      page = <TeachPage />;
      break;
    case "decks":
      page = sub ? <DeckEditor key={sub} id={sub} jobId={route.query.get("job")} /> : <DeckLibrary />;
      break;
    case "play":
      page = <PlayPage route={route} />;
      break;
    case "stats":
      page = <PodStatsPage />;
      break;
    case "assets":
      page = <AssetManager />;
      break;
    case "settings":
      page = <div className="page settings-page"><h1>Settings</h1><SettingsPanel at={sub} /></div>;
      break;
    default:
      page = <Home />;
  }

  const home = !section;
  const link = (n: Destination) => (
    <a key={n.key} href={n.href} title={n.title} className={section === n.key ? "active" : ""} aria-current={section === n.key ? "page" : undefined}>
      {n.label}
    </a>
  );
  return (
    <div className={`app ${home ? "app-home" : ""}`}>
      {!home && <button className="skip-link" onClick={() => main.current?.focus()}>Skip to content</button>}
      {!home && <nav className="topnav">
        <a className="brand" href="#/">Fyodor</a>
        {NAV.filter((n) => n.group === "main").map(link)}
        <span className="spacer" />
        {NAV.filter((n) => n.group === "tools").map(link)}
      </nav>}
      <main className="app-main" ref={main} tabIndex={-1}>{page}</main>
      <Toasts />
      <PromptHost />
      <ContextMenuHost />
    </div>
  );
}
