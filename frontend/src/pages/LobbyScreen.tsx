import { useEffect, useMemo, useRef, useState } from "react";
import { CardFace } from "../cards/CardFace";
import { ColorPips } from "../components/ColorPips";
import { CopyButton } from "../components/CopyButton";
import { Modal } from "../components/Modal";
import { askConfirm, askText } from "../components/Prompt";
import { useDismiss } from "../components/dismiss";
import { CONFIGURABLE_RULES, MULLIGAN_RULES, MulliganEditor, draftPolicy, rememberPolicy } from "../components/MulliganEditor";
import { toast, toastError } from "../components/Toasts";
import { InternetInvite, SharedChip } from "../game/InternetInvite";
import { useTunnelState } from "../services/share";
import { inviteCodeKey, showInvitePopover } from "./lanBits";
import { navigate, useHashRoute } from "../hooks/useHashRoute";
import { ApiError } from "../services/api";
import { listDecks } from "../services/decks";
import {
  arrangeLobbySeats,
  broughtDecks,
  changeLobbySeat,
  clearLobbyDeck,
  closeGame,
  forgetMyDeck,
  kickFromLobby,
  addLobbyBot,
  leaveLobby,
  myDecks,
  importPersonalDeck,
  joinGame,
  personalCollection,
  rememberSeat,
  seatToken,
  stored,
  syncPersonalCollection,
  rememberMyDeck,
  setLobbyProfile,
  setLobbyReady,
  startLobbyGame,
  submitLobbyDeck,
  updateLobbySettings,
  type BroughtLibrary,
  type LobbyDeckBody,
  type MyDeck,
  lanInfo,
} from "../services/games";
import { useGame } from "../state/gameStore";
import { activeProfile } from "../state/prefs";
import { contrast } from "../theme/planes";
import type { DeckSummary } from "../types/decks";
import { SPECTATOR, type LobbySeat, type LobbySettings, type LobbyView } from "../types/game";
import { TablePermissionsSetting } from "./TablePermissionsSetting";
import { PlanechaseSetting } from "./PlanechaseSetting";
import { TurnClockSetting, clockPatch } from "./TurnClockSetting";
import { CedhSetting } from "./CedhSetting";
import { CedhChip } from "../game/CedhChip";
import { CEDH_LOCK, CEDH_TITLE } from "../game/cedh";
import { SANDBOX_HINT, SANDBOX_LOCK, TABLE_FORMATS, isSandbox, nightName } from "../game/tableFormat";
import { ownDecks, type OwnDeck, type OwnDecks } from "./lanBits";
import { CommanderArt } from "./CommanderArt";
import { ExportMyDecks, PersonalDeckImports } from "./PersonalDeckImports";
import { SessionRecap } from "./SessionRecap";
import { hostCanStart } from "./lobbyStart";
import { TURN_ORDER_LABEL, canNudge, miniSeats, moveSeat, nudgeSeat, previewLine, previewParts, type TurnOrderMode } from "./seating";
import "./lobby.css";
import { Icon } from "../components/Icon";
import { BOT_LEVELS, DEFAULT_BOT_LEVEL, botLevelName } from "../game/botSeat";
import { BotDeckSources } from "./BotDeckSources";
import type { BotLevel } from "../types/game";

export const DECK_PRIVACY_LABEL: Record<LobbySettings["deck_privacy"], string> = {
  private: "Private",
  commander_only: "Commander only",
  public: "Public",
};
const DECK_PRIVACY_HINT: Record<LobbySettings["deck_privacy"], string> = {
  private: "Others see only how many cards you brought.",
  commander_only: "Others see your commander(s), colors and deck name — not the list.",
  public: "Everyone can read every deck list before the game.",
};
export const MULLIGAN_LABEL: Record<string, string> = Object.fromEntries(MULLIGAN_RULES);
const MAX_FILE = 2 * 1024 * 1024;
/** The host's choice of first player, in a word or two (the full rule is the button's tooltip). */
const MODE_NAME: Record<TurnOrderMode, string> = { pod: "Pod rule", random: "Random", seats: "Seat order" };
const AUTOMATION_NAME = { off: "Off", assisted: "Assisted", full: "Full" } as const;
const TURN_ORDER_HINT: Record<TurnOrderMode, string> = {
  pod: "Everyone rolls a d20 for the first game; then the winner goes last.",
  random: "A random first player, then around the table.",
  seats: "Seat 1 goes first, then around the table.",
};
const AUTOMATION_HINT = {
  off: "The manual table: nothing is enforced.",
  assisted: "Validates and asks before important steps.",
  full: "Supported rules happen by themselves.",
} as const;

/**
 * Pregame table: take a seat, bring your own deck, get ready; the host starts the game. The room is drawn as the table it
 * is: each player's commander stands on the felt at their seat, open seats are empty chairs, the next game's order and
 * tonight's score sheet lie at the near edge, and Ready / Start sit on the table's front rail.
 */
export function LobbyScreen({ lobby }: { lobby: LobbyView }) {
  const gameId = lobby.game.id;
  const me = lobby.seats.find((s) => s.id === lobby.viewer) ?? null;
  const [choosing, setChoosing] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [dragOver, setDragOver] = useState<string | null>(null);
  const tunnel = useTunnelState(); // (the LAN room code means nothing to a friend on the invite link)
  const invite = useInviteLink(lobby.is_host ? lobby.game.code : null);
  const [inviteOpen, setInviteOpen] = useState(false);
  const fromTeach = useHashRoute().query.get("from") === "teach";
  const setLobby = (l: LobbyView) => useGame.getState().applyLobby(l);
  // -- bring my decks -- the decks this seat brought: from the player's own Fyodor (sent with the join), or this browser's My decks
  const [brought, setBrought] = useState<BroughtLibrary | null>(null);
  const [savedVersion, setSavedVersion] = useState(0);
  const seated = !!me && me.id !== SPECTATOR;
  useEffect(() => {
    if (!seated) return;
    broughtDecks(gameId).then(setBrought, () => setBrought(null));
  }, [gameId, seated, me?.id]);
  const own = useMemo(() => (seated ? ownDecks(brought, myDecks()) : null), [seated, brought, savedVersion]);

  const [addingBot, setAddingBot] = useState<string | null>(null); // -- LAN bots -- the open seat the host is seating a bot in
  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    try {
      const res = await fn();
      if (res && typeof res === "object" && "seats" in res) setLobby(res as LobbyView);
    } catch (e) {
      toastError(e);
    } finally {
      setBusy(false);
    }
  };

  const canStart = lobby.is_host && hostCanStart(lobby.start_blockers, me);
  const start = async (force: boolean) => {
    if (force && !(await askConfirm("Start without waiting?", {
      body: `${lobby.start_blockers.join("\n")}\n\nPlayers without a deck get empty libraries.`, confirm: "Start game",
    }))) return;
    await run(async () => {
      // the host's own Ready is the one thing left: send it as a player would, then Start (the server still decides)
      if (!force && me && !me.ready) await setLobbyReady(gameId, true);
      return startLobbyGame(gameId, { force, first_player: "random" });
    });
  };
  const closeTable = async () => {
    if (!(await askConfirm(`Close “${s.name}”?`, {
      body: "No game is running, so nothing is saved. Players are sent back to Play.", confirm: "Close table", danger: true,
    }))) return;
    await run(async () => {
      await closeGame(gameId);
      navigate("/play");
    });
  };
  // -- seating -- the host arranges the seats: arrows on each seat, or drag its grip onto another seat
  const seatIds = lobby.seats.map((x) => x.id);
  const arrange = async (order: string[]) => {
    if (order.join() !== seatIds.join()) await run(() => arrangeLobbySeats(gameId, order));
  };
  // an arrow keeps the keyboard on the player it moved (their seat number just changed)
  const nudge = (id: string, delta: -1 | 1) => {
    const order = nudgeSeat(seatIds, id, delta);
    const to = `p${order.indexOf(id) + 1}`;
    void arrange(order).then(() => requestAnimationFrame(() => {
      const button = (dir: string) => document.querySelector<HTMLButtonElement>(`[data-testid="seat-${dir}-${to}"]:not(:disabled)`);
      (button(delta < 0 ? "earlier" : "later") ?? button(delta < 0 ? "later" : "earlier"))?.focus();
    }));
  };
  const arrangingFor = (seat: LobbySeat): Arranging | null => lobby.is_host ? {
    earlier: canNudge(seatIds, seat.id, -1) ? () => nudge(seat.id, -1) : null,
    later: canNudge(seatIds, seat.id, 1) ? () => nudge(seat.id, 1) : null,
    dropOn: (from) => void arrange(moveSeat(seatIds, from, seat.id)),
    over: dragOver === seat.id,
    setOver: (on) => setDragOver(on ? seat.id : null),
  } : null;

  const s = lobby.settings;
  const claimed = lobby.seats.filter((x) => x.claimed);
  const open = lobby.seats.filter((x) => !x.claimed);
  return (
    <div className="lobby" data-testid="lobby">
      <header className="lobby-top">
        {fromTeach
          ? <a className="back-link" href="#/teach" aria-label="Back to Teach Fyodor">← <span className="bl-word">Teach Fyodor</span></a>
          : <a className="back-link" href="#/play" aria-label="Back to Play">← <span className="bl-word">Play</span></a>}
        <div className="lobby-title">
          <h1 title={s.name}>{s.name}</h1>
          <p className="lobby-sub">
            <span data-testid="lobby-format" title={isSandbox(s.format) ? SANDBOX_HINT : undefined}>{nightName(s.format)}</span>
            <span>{claimed.length} of {lobby.seats.length} seats taken</span>
            {lobby.spectators > 0 && <span>{lobby.spectators} watching</span>}
          </p>
        </div>
        <div className="lobby-door">
          {s.cedh && <CedhChip />}
          {lobby.game.shared && <SharedChip />}
          {lobby.game.code && tunnel === false && <RoomCode code={lobby.game.code} />}
          {showInvitePopover(lobby.is_host, invite) && <InviteControl gameId={gameId} link={invite} code={lobby.game.code} open={inviteOpen} setOpen={setInviteOpen} />}
        </div>
      </header>

      <main className="lobby-table">
        <div className={`seat-row ${claimed.length ? "" : "all-open"}`} style={{
          ["--cols" as string]: claimed.length
            ? `repeat(${claimed.length}, minmax(0, var(--plinth-w)))${open.length ? " minmax(216px, var(--chairs-w, 272px))" : ""}`
            : "minmax(0, 1fr)",
        }}>
          {claimed.map((seat) => (
            <SeatPlinth
              key={seat.id}
              seat={seat}
              mine={seat.id === lobby.viewer}
              lobby={lobby}
              busy={busy}
              onChoose={() => setChoosing(true)}
              onRun={run}
              arranging={arrangingFor(seat)}
              own={seat.id === lobby.viewer ? own : null}
              onPick={(d) => void run(() => bringDeck(gameId, d.body, { remember: !own?.brought }).finally(() => setSavedVersion((v) => v + 1)))}
              onBotDeck={() => setAddingBot(seat.id)}
            />
          ))}
          {open.length > 0 && (
            <div className="open-seats">
              {lobby.is_host && invite && (
                <InvitePlate link={invite} code={lobby.game.code} onInternet={showInvitePopover(lobby.is_host, invite) ? () => setInviteOpen(true) : null} />
              )}
              {open.map((seat) => (
                <OpenSeat key={seat.id} seat={seat} lobby={lobby} busy={busy} onRun={run} arranging={arrangingFor(seat)}
                  onAddBot={() => setAddingBot(seat.id)} />
              ))}
            </div>
          )}
        </div>

        <div className="table-front">
          <NextGame lobby={lobby} busy={busy} onRun={run} onSettings={() => setSettingsOpen(true)} />
          {lobby.night && lobby.night.length > 0 && <SessionRecap games={lobby.night} seats={lobby.seats} />}
        </div>
      </main>

      <footer className="lobby-rail">
        <div className="rail-status" role="status">
          {claimed.length > 0 && (
            <ul className="rail-seats" aria-label="Who is ready">
              {claimed.map((x) => (
                <li key={x.id} className={x.ready ? "ready" : ""} title={`${x.name}: ${x.ready ? "ready" : x.deck ? "not ready" : "choosing a deck"}`}>
                  <SeatChip seat={x} text={chipText(x)} />
                  {x.ready && <span className="rail-check"><Icon name="check" size={11} /></span>}
                </li>
              ))}
            </ul>
          )}
          <span className="rail-words">
            {lobby.start_blockers.length === 0 ? (
              <span className="ok">Everyone is ready.</span>
            ) : (
              lobby.start_blockers.map((b, i) => <span key={i}>{b}</span>)
            )}
          </span>
        </div>
        <div className="rail-actions">
          {me && !me.host && (
            <button className="tt-btn ghost" disabled={busy} onClick={() => void run(async () => {
              await leaveLobby(gameId);
              navigate("/play");
            })}>Leave table</button>
          )}
          {lobby.is_host && <button className="tt-btn ghost" disabled={busy} onClick={() => void closeTable()}>Close table</button>}
          {!me && !lobby.is_host && <button className="tt-btn ghost" onClick={() => navigate("/play")}>Stop watching</button>}
          {!lobby.is_host && (
            <span className="rail-hint">
              {!me && open.length > 0 && lobby.game.code ? "To play, press Take this seat on an open seat." : "The host starts the game when everyone is ready."}
            </span>
          )}
          {lobby.is_host && !canStart && (
            <button className="tt-btn ghost" disabled={busy} onClick={() => void start(true)} title="Start now; players without a deck get empty libraries">
              Start without waiting…
            </button>
          )}
          {me && (
            <button
              className={`rail-btn ready-btn ${me.ready ? "is-ready" : canStart ? "steel" : ""}`}
              data-testid="ready"
              aria-pressed={me.ready}
              disabled={busy || !me.deck}
              title={!me.deck ? "Choose a deck first" : me.ready ? "You're ready. Press again if you need more time." : me.deck.warning_count ? "Your deck has warnings: ready to play it as it is" : undefined}
              onClick={() => void run(() => setLobbyReady(gameId, !me.ready))}
            >
              {me.ready ? <><Icon name="check" size={17} />Ready</> : me.deck?.warning_count ? "Ready anyway" : "Ready"}
            </button>
          )}
          {lobby.is_host && (
            <button className="rail-btn start-btn" data-testid="start-game" disabled={busy || !canStart} onClick={() => void start(false)}
              title={canStart ? undefined : `Waiting: ${lobby.start_blockers.join("; ")}`}>
              Start game
            </button>
          )}
        </div>
      </footer>

      {choosing && me && (
        <ChooseDeck gameId={gameId} brought={brought?.decks.length ? brought : null}
          onClose={() => { setChoosing(false); setSavedVersion((v) => v + 1); }}
          onDone={(l) => { setLobby(l); setChoosing(false); setSavedVersion((v) => v + 1); }} />
      )}
      {settingsOpen && <SettingsDialog lobby={lobby} onClose={() => setSettingsOpen(false)} onSaved={setLobby} />}
      {addingBot && <AddBotDialog lobby={lobby} seat={addingBot} bot={lobby.seats.find((s) => s.id === addingBot && s.bot) ?? null} onClose={() => setAddingBot(null)}
        onDone={(l) => { setLobby(l); setAddingBot(null); }} />}
    </div>
  );
}

const INK_DARK = "#15120e";
const INK_LIGHT = "#f7f0e2";
/** Dark ink on a light seat colour, light ink on a dark one. */
function inkOn(color: string): string {
  try {
    return contrast(color, INK_DARK) >= contrast(color, INK_LIGHT) ? INK_DARK : INK_LIGHT;
  } catch {
    return INK_LIGHT;
  }
}

/** -- playtest (nov 17) -- a seat chip's mark: the initial, or a bot's robot glyph (Bob and the bot both showed "B"). */
function chipText(x: LobbySeat): React.ReactNode {
  return x.bot ? <Icon name="bot" size={12} label="Bot" /> : x.name.slice(0, 1).toUpperCase();
}

/** A seat's chip: its colour (the player's identity at the table) with its number or initial, never colour alone. */
function SeatChip({ seat, text, mine, onColor }: { seat: LobbySeat; text: React.ReactNode; mine?: boolean; onColor?: (color: string) => void }) {
  const ink = inkOn(seat.color);
  // a mid-tone colour reaches neither ink at 4.5:1: the number keeps a thin edge in the other one
  const style = {
    ["--seat" as string]: seat.color,
    ["--seat-ink" as string]: ink,
    ["--seat-ink-edge" as string]: ink === INK_DARK ? "0 0 2px rgba(255, 248, 235, 0.55)" : "0 1px 2px rgba(0, 0, 0, 0.75)",
  };
  if (mine && onColor) {
    return (
      <label className="seat-chip mine" style={style} title="Your colour: click to change it">
        <span aria-hidden>{text}</span>
        <input type="color" className="seat-color" value={seat.color} aria-label="Your colour" onChange={(e) => onColor(e.target.value)} />
      </label>
    );
  }
  return <span className="seat-chip" style={style} aria-hidden>{text}</span>;
}

/** The room code players type on the Play screen; click to copy it. */
function RoomCode({ code }: { code: string }) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const t = window.setTimeout(() => setCopied(false), 1600);
    return () => window.clearTimeout(t);
  }, [copied]);
  return (
    <button
      className="room-code"
      title="Copy room code"
      onClick={() => void navigator.clipboard?.writeText(code).then(() => setCopied(true), () => undefined)}
    >
      <small aria-live="polite">{copied ? "Copied" : "Room"}</small>
      <b data-testid="room-code">{code}</b>
    </button>
  );
}

/** The link the host sends the pod: it opens Join with the room code already filled in (null until it's known to work). */
function useInviteLink(code: string | null): string | null {
  const [addr, setAddr] = useState<string | null>(null);
  useEffect(() => {
    if (!code) return;
    lanInfo().then((i) => setAddr(i.reachable && i.addresses[0] ? `http://${i.addresses[0]}:${i.port}` : null), () => setAddr(null));
  }, [code]);
  return addr && code ? `${addr}/#/play?code=${code}&join=1` : null; // (joins at once with the player's own name, else asks for it)
}

function InviteControl({ gameId, link, code, open, setOpen }: {
  gameId: string; link: string | null; code: string | null; open: boolean; setOpen: (open: boolean) => void;
}) {
  const box = useRef<HTMLDivElement>(null);
  const toggle = useRef<HTMLButtonElement>(null);
  useDismiss(open, () => {
    const inside = box.current?.contains(document.activeElement);
    setOpen(false);
    if (inside) toggle.current?.focus(); // (Escape from inside the popover: the keyboard goes back to its button)
  }, box);
  return (
    <div className="invite" ref={box} data-testid="invite-link">
      <button ref={toggle} className="tt-btn invite-btn" aria-expanded={open} aria-controls="invite-pop" onClick={() => setOpen(!open)}>
        <LinkGlyph />Invite
      </button>
      {open && (
        <div className="invite-pop" id="invite-pop" role="group" aria-label="Invite players">
          {link && (
            <>
              <p>Friends on your network open this link:</p>
              <div className="invite-row">
                <input readOnly value={link} aria-label="Invite link" onFocus={(e) => e.currentTarget.select()} autoFocus />
                <CopyButton text={link} label="Copy link" done="Copied" />
              </div>
              {code && <p className="invite-or">Or they type the room code <b>{code}</b> on the Play screen.</p>}
            </>
          )}
          <InternetInvite gameId={gameId} />
        </div>
      )}
    </div>
  );
}

/** The host's invite, once, above the open seats: the LAN link to copy, the room code to type, and the way to an internet link. */
function InvitePlate({ link, code, onInternet }: { link: string; code: string | null; onInternet: (() => void) | null }) {
  return (
    <section className="lobby-invite" aria-label="Invite players">
      <div className="invite-row">
        <input readOnly value={link} aria-label="Invite link" onFocus={(e) => e.currentTarget.select()} />
        <CopyButton text={link} label={<><LinkGlyph />Copy link</>} done="Copied" />
      </div>
      {code && <p className="invite-or">Or they open <b>{new URL(link).origin}</b> and type room code <b>{code}</b></p>}
      {onInternet && <button type="button" className="tt-link" onClick={onInternet}>Make an internet link…</button>}
    </section>
  );
}

function LinkGlyph() {
  return (
    <svg className="icon" width={16} height={16} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1.2 1.2M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1.2-1.2" />
    </svg>
  );
}

/** An empty chair: a high-backed seat drawn on the icon grid. */
/** An open seat's chair (the icon family's own, as on the Play page). */
function ChairGlyph() {
  return <Icon name="chair" size={28} />;
}

function WarnGlyph() {
  return (
    <svg className="icon warn-glyph" width={14} height={14} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M12 3.5l9.5 16.5h-19zM12 10v4.5M12 17.5h.01" />
    </svg>
  );
}

/**
 * -- seating -- the next game's order for everyone, the table's house rules, and for the host how the first player is decided
 * and the table settings (a host-only table control can sit beside Table settings in `.nx-host`).
 */
function NextGame({ lobby, busy, onRun, onSettings }: {
  lobby: LobbyView;
  busy: boolean;
  onRun: (fn: () => Promise<unknown>) => Promise<void>;
  onSettings: () => void;
}) {
  const parts = previewParts(lobby);
  const mode: TurnOrderMode = lobby.settings.turn_order ?? "pod";
  const s = lobby.settings;
  const seat = (id: string) => lobby.seats.find((x) => x.id === id);
  const seated = lobby.seats.filter((x) => x.claimed).map((x) => x.id);
  const level = s.automation ?? "off";
  return (
    <section className="next-game" aria-labelledby="next-game-title" data-testid="seating-bar">
      <MiniTable lobby={lobby} order={parts.order.length ? parts.order : seated} first={parts.first} d20={parts.source === "d20" || parts.source === "d20_first"} />
      <div className="nx-body">
        <h2 id="next-game-title">Next game</h2>
        <div className="nx-order" data-testid="turn-preview">
          {parts.note ? (
            <>
              <span className="sr-only">{previewLine(lobby)}</span>
              {parts.order.length > 0 && (
                <ol className="nx-seq" aria-hidden>
                  {parts.order.map((id) => {
                    const x = seat(id);
                    return x ? <li key={id}><SeatChip seat={x} text={chipText(x)} />{x.name}</li> : null;
                  })}
                </ol>
              )}
              <p className="nx-note" aria-hidden>{parts.note}</p>
            </>
          ) : (
            <p className="nx-note">Waiting for players.</p>
          )}
        </div>
        {lobby.is_host && s.cedh ? (
          <div className="nx-mode" role="group" aria-label="First player" data-testid="seating-mode">
            <span className="nx-label">First player</span>
            <span className="locked-value" data-testid="seating-mode-locked" aria-describedby="nx-cedh-why">
              <Icon name="lock" size={14} label="Locked" />d20 (cEDH match)
            </span>
            <span className="nx-hint" id="nx-cedh-why">{CEDH_LOCK} Switch it off in Table settings.</span>
          </div>
        ) : lobby.is_host && (
          <div className="nx-mode" role="group" aria-label="First player" data-testid="seating-mode">
            <span className="nx-label">First player</span>
            <span className="nx-segs">
              {(["pod", "random", "seats"] as const).map((m) => (
                <button key={m} className={mode === m ? "on" : ""} aria-pressed={mode === m} title={TURN_ORDER_LABEL[m]} disabled={busy}
                  onClick={() => mode !== m && void onRun(() => updateLobbySettings(lobby.game.id, { turn_order: m }))}>
                  {MODE_NAME[m]}
                </button>
              ))}
            </span>
          </div>
        )}
        {lobby.is_host && seated.length > 1 && <p className="nx-hint">Drag a seat by its grip, or use its arrows, to change places.</p>}
      </div>
      <div className="nx-foot">
      <dl className="house-rules">
        {s.cedh && <div title={CEDH_TITLE}><dt>Match</dt><dd>cEDH</dd></div>}
        <div><dt>Starting life</dt><dd>{s.starting_life ?? 40}</dd></div>
        <div className={lobby.mulligan?.needs_definition ? "warn" : undefined}>
          <dt>Mulligan</dt>
          <dd>{lobby.mulligan?.display_name ?? MULLIGAN_LABEL[s.mulligan_rule] ?? s.mulligan_rule}{lobby.mulligan?.needs_definition ? " (not defined yet)" : ""}</dd>
        </div>
        <div title={DECK_PRIVACY_HINT[s.deck_privacy]}><dt>Deck privacy</dt><dd>{DECK_PRIVACY_LABEL[s.deck_privacy]}</dd></div>
        <div><dt>Automation</dt><dd>{AUTOMATION_NAME[level]}</dd></div>
        {level === "off" && <div><dt>Response helper</dt><dd>{s.priority_helper === "simple" ? "On" : "Off"}</dd></div>}
      </dl>
      {lobby.is_host && (
        <div className="nx-host">
          <button className="tt-btn" onClick={onSettings}><Icon name="gear" size={15} />Table settings</button>
        </div>
      )}
      </div>
    </section>
  );
}

/**
 * The seat preview: the table in miniature, seated as the 3D table will seat it (the viewer nearest, turn order clockwise),
 * the first player ringed when it is known.
 */
function MiniTable({ lobby, order, first, d20 }: { lobby: LobbyView; order: string[]; first: string | null; d20: boolean }) {
  const W = 156;
  const H = 108;
  const top = 24;
  const bottom = H - 24;
  const placed = miniSeats(order, lobby.viewer);
  const seat = (id: string) => lobby.seats.find((x) => x.id === id);
  const names = order.map((id) => seat(id)?.name ?? id).join(", ");
  return (
    <svg className="mini-table" width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img"
      aria-label={order.length ? `Seating, clockwise: ${names}` : "Nobody is seated yet"}>
      <rect className="mt-rim" x={8} y={top} width={W - 16} height={bottom - top} rx={18} />
      <rect className="mt-felt" x={13} y={top + 5} width={W - 26} height={bottom - top - 10} rx={14} />
      <g className="mt-turn" transform={`translate(${W / 2} ${H / 2})`}>
        <path d="M -9.6 -11.5 A 15 15 0 1 1 -14.6 3.4" />
        <path d="M -14.6 3.4 l -1.5 4.8 M -14.6 3.4 l 3.4 3.7" />
        {d20 && <path className="mt-die" d="M 0 -8 L 7 -4 L 7 4 L 0 8 L -7 4 L -7 -4 Z M 0 -8 L -4.5 3 L 4.5 3 Z M -7 4 L -4.5 3 M 7 4 L 4.5 3 M 0 8 L -4.5 3 M 0 8 L 4.5 3" />}
      </g>
      {placed.map((p) => {
        const x = seat(p.id);
        if (!x) return null;
        const cx = 0.5 * W + (p.x - 0.5) * W * 0.95;
        const cy = p.y ? bottom : top;
        return (
          <g key={p.id} className={`mt-seat ${p.id === lobby.viewer ? "me" : ""}`}>
            {p.id === first && <circle cx={cx} cy={cy} r={15} className="mt-first" />}
            <circle cx={cx} cy={cy} r={11.5} fill={x.color} className="mt-chip" />
            {x.bot ? <g transform={`translate(${cx - 7} ${cy - 7})`} color={inkOn(x.color)}><Icon name="bot" size={14} /></g>
              : <text x={cx} y={cy + 4.2} fill={inkOn(x.color)}>{x.name.slice(0, 1).toUpperCase()}</text>}
          </g>
        );
      })}
    </svg>
  );
}

/** -- seating -- the host's controls for one seat (null for everyone else). */
interface Arranging {
  earlier: (() => void) | null;
  later: (() => void) | null;
  dropOn: (from: string) => void;
  over: boolean;
  setOver: (on: boolean) => void;
}

const SEAT_DRAG = "application/x-fyodor-seat";

/** Drop handlers for a seat the host can drag another seat onto. */
function dropProps(arranging: Arranging | null) {
  if (!arranging) return {};
  return {
    onDragOver: (e: React.DragEvent) => {
      if (!e.dataTransfer.types.includes(SEAT_DRAG)) return;
      e.preventDefault();
      e.dataTransfer.dropEffect = "move";
      if (!arranging.over) arranging.setOver(true);
    },
    onDragLeave: (e: React.DragEvent) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) arranging.setOver(false); },
    onDrop: (e: React.DragEvent) => {
      const from = e.dataTransfer.getData(SEAT_DRAG);
      arranging.setOver(false);
      if (!from) return;
      e.preventDefault();
      arranging.dropOn(from);
    },
  };
}

/** A taken seat: the player's name plate, their commander on the felt (lit once they're ready) and their deck. */
function SeatPlinth({ seat, mine, lobby, busy, onChoose, onRun, arranging, own, onPick, onBotDeck }: {
  seat: LobbySeat;
  mine: boolean;
  lobby: LobbyView;
  busy: boolean;
  onChoose: () => void;
  onRun: (fn: () => Promise<unknown>) => Promise<void>;
  arranging: Arranging | null;
  /** the decks this player brought (their own seat only), one click each */
  own: OwnDecks | null;
  onPick: (deck: OwnDeck) => void;
  /** -- LAN bots -- the host picks (or changes) the deck of the bot in this seat */
  onBotDeck: () => void;
}) {
  const gameId = lobby.game.id;
  const hostsBot = !!seat.bot && lobby.is_host;
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(seat.name);
  const deck = seat.deck;
  const state = seat.ready ? "ready" : deck ? "deck" : "choosing";
  const number = seat.id.slice(1);

  const cmdId = deck?.commander_ids?.[0] ?? null;
  const cov = deck?.coverage;
  const covTotal = cov ? cov.FULL + cov.PARTIAL + cov.REVIEW + cov.MANUAL : 0;
  const title = deck?.commanders?.length ? deck.commanders.join(" & ") : deck ? (deck.name ?? "Private deck") : null;
  return (
    <section className={`plinth ${state} ${mine ? "mine" : ""} ${arranging?.over ? "drop-target" : ""}`}
      style={{ ["--seat" as string]: seat.color }} data-testid={`seat-${seat.id}`} aria-label={`Seat ${number}: ${seat.name}`}
      {...dropProps(arranging)}>
      <header className="pl-plate">
        <SeatChip seat={seat} text={number} mine={mine} onColor={(color) => void onRun(() => setLobbyProfile(gameId, { color }))} />
        <div className="pl-who">
          <h2 className="pl-head">
          {mine && editing ? (
            <form className="seat-name-edit" onSubmit={(e) => {
              e.preventDefault();
              setEditing(false);
              if (name.trim() && name.trim() !== seat.name) void onRun(() => setLobbyProfile(gameId, { name: name.trim() }));
            }}>
              <input autoFocus value={name} maxLength={40} aria-label="Your name" onChange={(e) => setName(e.target.value)}
                onBlur={(e) => e.currentTarget.form?.requestSubmit()} />
            </form>
          ) : mine ? (
            <button className="pl-name" title="Rename" onClick={() => { setName(seat.name); setEditing(true); }}>{seat.name}</button>
          ) : (
            <span className="pl-name">{seat.name}</span>
          )}
          </h2>
          <span className="pl-tags">
            <span>Seat {number}</span>
            {seat.host && <span>Host</span>}
            {mine && <span className="you">You</span>}
            {seat.bot && <span className="bot" data-testid={`seat-bot-${seat.id}`}>Bot · {botLevelName(seat.bot)}</span>}
            {!seat.connected && !seat.bot && <span className="away">Not connected</span>}
          </span>
        </div>
        {seat.connected && <span className="presence on" role="img" aria-label="Connected" title="Connected" />}
        {(arranging || (lobby.is_host && !seat.host)) && (
          <span className="pl-tools">
            {arranging && (
              <span className="seat-move" role="group" aria-label={`Move ${seat.name}`}>
                <button className="tt-icon" disabled={busy || !arranging.earlier} onClick={() => arranging.earlier?.()}
                  title={`Move ${seat.name} one seat earlier`} aria-label={`Move ${seat.name} one seat earlier`} data-testid={`seat-earlier-${seat.id}`}>
                  <Icon name="left" size={15} />
                </button>
                <span className="seat-grip" draggable={!busy} title={`Drag ${seat.name} onto another seat`} aria-hidden
                  onDragStart={(e) => { e.dataTransfer.setData(SEAT_DRAG, seat.id); e.dataTransfer.effectAllowed = "move"; }}
                  onDragEnd={() => arranging.setOver(false)}>
                  <Icon name="grip" size={15} />
                </span>
                <button className="tt-icon" disabled={busy || !arranging.later} onClick={() => arranging.later?.()}
                  title={`Move ${seat.name} one seat later`} aria-label={`Move ${seat.name} one seat later`} data-testid={`seat-later-${seat.id}`}>
                  <Icon name="right" size={15} />
                </button>
              </span>
            )}
            {lobby.is_host && !seat.host && (
              <button className="tt-icon pl-kick" title={`Remove ${seat.name} from the table`} aria-label={`Remove ${seat.name} from the table`} onClick={() => {
                void askConfirm(`Remove ${seat.name} from the table?`, { confirm: "Remove", danger: true })
                  .then((yes) => { if (yes) void onRun(() => kickFromLobby(gameId, seat.id)); });
              }}><Icon name="close" size={14} /></button>
            )}
          </span>
        )}
      </header>

      {seat.bot && lobby.is_host && ( // -- LAN bots -- how well it plays (the host's)
        <span className="lobby-bot-levels" role="radiogroup" aria-label={`${seat.name}: level`}>
          {BOT_LEVELS.map((l) => (
            <button key={l.id} className={seat.bot === l.id ? "on" : ""} aria-pressed={seat.bot === l.id} title={l.hint} disabled={busy}
              data-testid={`seat-bot-level-${seat.id}-${l.id}`}
              onClick={() => seat.bot !== l.id && void onRun(() => addLobbyBot(gameId, { seat: seat.id, level: l.id }))}>{l.label}</button>
          ))}
        </span>
      )}
      <div className={`pl-art ${deck ? "" : "empty"}`}>
        {cmdId ? <CommanderArt id={cmdId} /> : deck ? <CommanderArt back /> : (
          <span className={`pl-slot ${mine ? "pl-slot-mine" : ""}`}>
            {mine ? (
              <>
                {/* the deck this seat is waiting for: a face-down card on the felt, under the button that brings it */}
                <span className="pl-waiting" aria-hidden><CardFace faceDown /><CardFace faceDown /></span>
                <button className="tt-btn brass pl-choose" disabled={busy} onClick={onChoose} data-testid="choose-deck">
                  <Icon name="cards" size={16} />Choose deck
                </button>
              </>
            ) : <Icon name="cards" size={28} />}
          </span>
        )}
        {!(mine && !deck) && ( // (my own empty seat: Choose deck and the footer already say there's no deck)
          <span className={`pl-status ${state}`} data-testid={`seat-status-${seat.id}`}>
            {state === "ready" ? <><Icon name="check" size={14} />Ready</> : state === "deck" ? "Not ready" : mine || seat.bot ? "No deck yet" : "Choosing a deck…"}
          </span>
        )}
      </div>

      <div className="pl-deck">
        {deck ? (
          <>
            <p className="pl-cmdr" title={title ?? undefined}>{title}</p>
            {(deck.commanders?.length || deck.color_identity) && (
              <p className="pl-sub">
                {deck.commanders?.length && deck.name && deck.name.trim().toLowerCase() !== (title ?? "").trim().toLowerCase()
                  ? <span className="pl-deckname">{deck.name}</span> : null}
                {deck.color_identity && <ColorPips colors={deck.color_identity} />}
              </p>
            )}
            <p className="pl-facts">
              <span><b>{deck.card_count}</b> cards</span>
              {cov && covTotal > 0 && !isSandbox(lobby.settings.format) && ( // (a Sandbox table starts manual: no automation to promise)
                <span title={`FULL ${cov.FULL} · PARTIAL ${cov.PARTIAL} · REVIEW ${cov.REVIEW} · MANUAL ${cov.MANUAL}`} data-testid={`coverage-${seat.id}`}>
                  <b>{Math.round((cov.FULL / covTotal) * 100)}%</b> automated
                </span>
              )}
              {!mine && !!deck.warning_count && (
                <span className="pl-checks" title={deck.warnings?.map((w) => w.message).join("\n")}>
                  <WarnGlyph />{deck.warning_count} deck check{deck.warning_count === 1 ? "" : "s"}
                </span>
              )}
            </p>
            {mine && seat.queued && !seat.ready && (
              <p className="seat-queued" data-testid="queued-deck">
                Next deck queued: <b>{deck.commanders?.length ? deck.commanders.join(" & ") : deck.name}</b>. Ready to use it, or change it.
              </p>
            )}
            {mine && !!deck.report?.unresolved?.length && (
              <p className="pl-warn" title={deck.report.unresolved.map((u) => u.name ?? u.line).join("\n")}>
                <WarnGlyph />Not in this table's card database, so they play as text proxies:{" "}
                {deck.report.unresolved.slice(0, 6).map((u) => u.name ?? u.line).join(", ")}{deck.report.unresolved.length > 6 ? ` and ${deck.report.unresolved.length - 6} more` : ""}
              </p>
            )}
            {mine && deck.warnings && deck.warnings.length > 0 && (
              <details className="deck-checks" data-testid="deck-checks">
                <summary>
                  <WarnGlyph />{deck.warning_count ? `${deck.warning_count} deck check${deck.warning_count === 1 ? "" : "s"}` : "Notes"} — you can play anyway
                </summary>
                <ul>{deck.warnings.map((w, i) => <li key={i} className={w.level}>{w.message}</li>)}</ul>
              </details>
            )}
          </>
        ) : (
          mine && own ? <OwnDeckPicks own={own} busy={busy} onPick={onPick} onMore={onChoose} /> : (
            <p className="pl-empty">{mine ? `Bring any ${isSandbox(lobby.settings.format) ? "" : "Commander "}deck: pick one you saved, paste a list or import it.`
              : seat.bot ? (lobby.is_host ? `${seat.name} needs a deck: choose one from this computer's library.` : `${seat.name} needs a deck: the host chooses it.`)
              : `${seat.name} is choosing a deck.`}</p>
          )
        )}
      </div>

      {(mine && deck) || (!mine && deck?.list) || hostsBot ? (
        <div className="pl-actions">
          {hostsBot && ( // (-- LAN bots -- a bot back from a restart may have no deck; the host gives it one here, no kick needed)
            <button className={`tt-btn ${deck ? "" : "brass"}`} disabled={busy} onClick={onBotDeck} data-testid={`bot-deck-${seat.id}`}>
              <Icon name="cards" size={14} />{deck ? "Change bot deck" : "Choose bot deck"}
            </button>
          )}
          {mine && deck && (
            <>
              <button className="tt-btn" disabled={busy} onClick={onChoose} data-testid="choose-deck">Change deck</button>
              <button className="tt-btn ghost" disabled={busy} onClick={() => void onRun(() => clearLobbyDeck(gameId))}>Clear</button>
            </>
          )}
          {!mine && deck?.list && <DeckListPeek list={deck.list} />}
        </div>
      ) : null}
    </section>
  );
}

/** -- bring my decks -- the decks this player brought, right on their seat: commander art, one click to play one. */
function OwnDeckPicks({ own, busy, onPick, onMore }: { own: OwnDecks; busy: boolean; onPick: (d: OwnDeck) => void; onMore: () => void }) {
  const shown = own.decks.slice(0, 4);
  return (
    <div className="pl-own" data-testid="own-decks">
      <p className="pl-own-head">{own.label}</p>
      <ul className="pl-own-grid">
        {shown.map((d) => (
          <li key={d.key}>
            <button className="pl-own-deck" disabled={busy} onClick={() => onPick(d)} aria-label={`Use “${d.name}”`}
              title={d.commanders.length ? `${d.name}: ${d.commanders.join(" & ")}` : d.name}>
              <span className="pl-own-art">{d.cover ? <CommanderArt id={d.cover} /> : <CommanderArt back />}</span>
              <span className="pl-own-name">{d.commanders.length ? d.commanders.join(" & ") : d.name}</span>
              {d.commanders.length > 0 && <span className="pl-own-sub">{d.name}</span>}
            </button>
          </li>
        ))}
      </ul>
      {own.decks.length > shown.length && (
        <button className="tt-link pl-own-more" onClick={onMore}>All {own.decks.length} of your decks…</button>
      )}
    </div>
  );
}

/** An open seat: an empty chair at the table, with the way to fill it from where you are. */
function OpenSeat({ seat, lobby, busy, onRun, arranging, onAddBot }: {
  seat: LobbySeat;
  lobby: LobbyView;
  busy: boolean;
  onRun: (fn: () => Promise<unknown>) => Promise<void>;
  arranging: Arranging | null;
  /** -- LAN bots -- the host seats a bot here */
  onAddBot: () => void;
}) {
  const gameId = lobby.game.id;
  const iAmSeated = lobby.seats.some((s) => s.id === lobby.viewer);
  const watcher = lobby.viewer === SPECTATOR && !lobby.is_host && !!lobby.game.code;
  const number = seat.id.slice(1);
  return (
    <section className={`open-seat ${arranging?.over ? "drop-target" : ""}`} data-testid={`seat-${seat.id}`} aria-label={`Seat ${number}: open`}
      {...dropProps(arranging)}>
      <span className="os-chair"><ChairGlyph /><b aria-hidden>{number}</b></span>
      <span className="os-text">
        <b>Seat {number}</b>
        <span>{watcher ? "Open: take it to play" : lobby.is_host ? "Open seat" : "Waiting for a player"}</span>
      </span>
      {iAmSeated || watcher || lobby.is_host ? (
        <span className="os-actions">
          {lobby.is_host && (
            <button className="tt-btn" disabled={busy} data-testid={`add-bot-${seat.id}`} title="Seat a bot the server plays for (a deck from this computer's library)"
              onClick={onAddBot}><Icon name="cards" size={14} />Add bot</button>
          )}
          {iAmSeated && (
            <button className="tt-btn" disabled={busy} onClick={() => void onRun(() => changeLobbySeat(gameId, seat.id))}>Sit here</button>
          )}
          {watcher && (
            <button className="tt-btn brass" disabled={busy} data-testid={`take-seat-${seat.id}`}
              title="Take this seat (a deck you queued while watching comes with you)"
              onClick={() => void onRun(() => takeSeat(lobby, seat.id))}>Take this seat</button>
          )}
        </span>
      ) : null}
    </section>
  );
}

/** -- LAN bots -- the host seats a bot: a deck from this computer's library and how well it plays (Full automation plays it). */
function AddBotDialog({ lobby, seat, bot, onClose, onDone }: {
  lobby: LobbyView; seat: string;
  /** the bot already in this seat (the host is choosing its deck), null for a new bot */
  bot: LobbySeat | null;
  onClose: () => void; onDone: (l: LobbyView) => void;
}) {
  const [decks, setDecks] = useState<DeckSummary[] | null>(null);
  const [level, setLevel] = useState<BotLevel>(bot?.bot ?? DEFAULT_BOT_LEVEL);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    listDecks().then(setDecks, (e) => {
      if (!(e instanceof ApiError && e.status === 403)) toastError(e);
      setDecks([]);
    });
  }, []);
  const add = async (deckId: string) => {
    setBusy(true);
    try {
      onDone(await addLobbyBot(lobby.game.id, { seat, deck_id: deckId, level }));
    } catch (e) {
      toastError(e);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Modal title={bot ? `Choose ${bot.name}'s deck` : `Add a bot to seat ${seat.slice(1)}`} onClose={onClose}>
      <p className="hint">The server plays it, through the same rules as everyone (rules automation must be Full). It never sees your hands.</p>
      {/* how well it plays, named and explained here (the hint was only a tooltip) */}
      <div className="lobby-bot-level-row">
        <span className="bds-head" id="add-bot-level">Plays</span>
        <div className="lobby-bot-levels" role="radiogroup" aria-labelledby="add-bot-level">
          {BOT_LEVELS.map((l) => (
            <button key={l.id} className={level === l.id ? "on" : ""} aria-pressed={level === l.id} title={l.hint} onClick={() => setLevel(l.id)}
              data-testid={`add-bot-level-${l.id}`}>{l.label}</button>
          ))}
        </div>
      </div>
      <p className="hint lobby-bot-level-hint">{BOT_LEVELS.find((l) => l.id === level)?.hint}.</p>
      <BotDeckSources value={null} hasLibrary={!!decks?.length} busy={busy} onPick={(id) => void add(id)} />
      <p className="bds-head lobby-bot-mine">Or one of your decks</p>
      <div className="deck-pick-list" data-testid="add-bot-decks">
        {decks === null && <p className="hint">Loading the decks…</p>}
        {decks?.length === 0 && <p className="hint">No decks in this computer's library: import one on the Decks page (on the host computer), or choose one above.</p>}
        {decks?.map((d) => (
          <button key={d.id} className="deck-pick" disabled={busy} onClick={() => void add(d.id)}>
            <b>{d.name}</b>
            <span className="hint">{d.commanders.join(" & ") || d.format}</span>
            <ColorPips colors={d.color_identity} />
          </button>
        ))}
      </div>
    </Modal>
  );
}

/**
 * (spectator activities) A spectator in the lobby takes an open seat; the deck they queued while watching comes with them
 * (the server moves it from their spectator token to the new seat).
 */
async function takeSeat(lobby: LobbyView, seat: string): Promise<void> {
  const gameId = lobby.game.id;
  const password = lobby.game.has_password ? await askText("Room password", "", { password: true, confirm: "Join" }) ?? undefined : undefined;
  if (lobby.game.has_password && password === undefined) return;
  const name = activeProfile().name === "Player" ? undefined : activeProfile().name;
  // (through the invite link the view has no room code: the invite code this browser joined with stands in for it)
  const code = lobby.game.code ?? stored(inviteCodeKey(gameId)) ?? "";
  const res = await joinGame({ code, seat, name, password }, seatToken(gameId));
  rememberSeat(gameId, res.token);
  useGame.getState().connect(gameId, { token: res.token });
}

function DeckListPeek({ list }: { list: { section: string; quantity: number; name: string }[] }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button className="tt-btn ghost" onClick={() => setOpen(true)}>View list</button>
      {open && (
        <Modal title="Deck list" onClose={() => setOpen(false)}>
          <div className="peek-list">
            {list.map((e, i) => (
              <div key={i}><span className="hint">{e.section === "main" ? "" : `${e.section} · `}</span>{e.quantity} {e.name}</div>
            ))}
          </div>
        </Modal>
      )}
    </>
  );
}

type Source = "brought" | "table" | "mine" | "archidekt" | "paste" | "file";

/** Put a deck in this seat: the lobby's personal import (deck checks, privacy), remembered in My decks when asked. */
async function bringDeck(gameId: string, body: LobbyDeckBody, opts: { remember: boolean; companion?: string }): Promise<LobbyView> {
  const imported = await importPersonalDeck(gameId, body);
  if (opts.remember || body.deck_id) rememberMyDeck(imported.name, body, imported.commanders, imported);
  const res = await submitLobbyDeck(gameId, { name: imported.name, text: imported.text,
    collection: personalCollection(), ...(opts.companion ? { companion_id: opts.companion } : {}) });
  const mine = res.seats.find((s) => s.id === res.viewer)?.deck;
  toast(`Deck ready: ${mine?.name ?? "deck"} (${mine?.card_count ?? 0} cards)`);
  return res;
}

function ChooseDeck({ gameId, brought, onClose, onDone }: {
  gameId: string;
  /** -- bring my decks -- the library this player's own Fyodor sent with their join: offered first */
  brought: BroughtLibrary | null;
  onClose: () => void;
  onDone: (l: LobbyView) => void;
}) {
  const [companion, setCompanion] = useState("");
  const [hostDecks, setHostDecks] = useState<DeckSummary[] | null>(null);
  const [saved, setSaved] = useState<MyDeck[]>(() => myDecks());
  const [addOpen] = useState(() => saved.length === 0); // "Add decks to My decks" starts open only while there are none
  const [source, setSource] = useState<Source>(brought ? "brought" : saved.length ? "mine" : "paste");
  const [url, setUrl] = useState("");
  const [text, setText] = useState("");
  const [name, setName] = useState("");
  const [file, setFile] = useState<{ name: string; body: LobbyDeckBody } | null>(null);
  const [busy, setBusy] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const [keepBrought, setKeepBrought] = useState(false);
  const tabList = useRef<HTMLDivElement>(null);
  useEffect(() => {
    // focus lands on the chosen source's tab (unless that source's own field took it), also when the table's decks arriving
    // switch the source away from a field that had it; arrows move between tabs
    const at = document.activeElement;
    if (!at || at === document.body || at.getAttribute("role") === "dialog") tabList.current?.querySelector<HTMLElement>('[aria-selected="true"]')?.focus();
  }, [source]);

  useEffect(() => {
    // The host's library is offered only on the host computer (the server enforces this too).
    listDecks().then(
      (d) => {
        setHostDecks(d);
        if (!saved.length && d.length) setSource((s) => (s === "brought" ? s : "table"));
      },
      (e) => {
        if (!(e instanceof ApiError && e.status === 403)) toastError(e);
        setHostDecks(null);
      },
    );
  }, [saved.length]);

  const savedChanged = async () => {
    setSaved(myDecks());
    try { useGame.getState().applyLobby(await syncPersonalCollection(gameId)); }
    catch (e) { toastError(e); }
  };

  const submit = async (body: LobbyDeckBody, remember: boolean) => {
    setBusy(true);
    try {
      onDone(await bringDeck(gameId, body, { remember, companion }));
    } catch (e) {
      toastError(e);
    } finally {
      setBusy(false);
    }
  };

  const readFile = async (f: File) => {
    if (f.size > MAX_FILE) {
      toast("That file is too large for a deck (2 MB max)", "error");
      return;
    }
    const content = await f.text();
    const isJson = f.name.toLowerCase().endsWith(".json") || content.trimStart().startsWith("{");
    const base = f.name.replace(/\.[^.]+$/, "");
    setFile({ name: f.name, body: isJson ? { json: content, name: base } : { text: content, name: base } });
  };

  const companions = Array.from(new Map(saved.flatMap(d => d.companions ?? []).map(c => [c.name, c])).values());
  const tabs: [Source, string][] = [
    ...(brought ? ([["brought", `Your decks, from ${brought.from ?? "your computer"}`]] as [Source, string][]) : []),
    ...(hostDecks ? ([["table", "Table decks"]] as [Source, string][]) : []),
    ["mine", "My decks"],
    ["archidekt", "Archidekt"],
    ["paste", "Paste list"],
    ["file", "File"],
  ];

  return (
    <Modal title="Bring a deck" onClose={onClose} wide>
      <div className="deck-src-tabs" role="tablist" aria-label="Where the deck comes from" ref={tabList}
        onKeyDown={(e) => {
          const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
          if (!step) return;
          e.preventDefault();
          const at = tabs.findIndex(([k]) => k === source);
          const next = tabs[(at + step + tabs.length) % tabs.length]![0];
          setSource(next);
          requestAnimationFrame(() => tabList.current?.querySelector<HTMLElement>('[aria-selected="true"]')?.focus());
        }}>
        {tabs.map(([key, label]) => (
          <button key={key} role="tab" aria-selected={source === key} tabIndex={source === key ? 0 : -1} className={`tt-tab ${source === key ? "on" : ""}`} onClick={() => setSource(key)}>
            {label}
          </button>
        ))}
      </div>
      {/* (a companion from My decks instead of the deck's own: offered only when My decks hold one; chosen before the deck) */}
      {companions.length > 0 && (
        <label className="field deck-src-companion">Companion from My decks (optional)
          <select value={companion} disabled={busy} onChange={e => setCompanion(e.target.value)}>
            <option value="">Use the deck's companion, if any</option>
            {companions.map(c => <option key={c.name} value={c.printing_id}>{c.name}</option>)}
          </select>
        </label>
      )}
      <div className="deck-src-body">
        {source === "brought" && brought && (
          <div className="deck-pick-list" data-testid="brought-decks">
            <p className="hint">Your decks from {brought.from ?? "your computer"}. Only you see this list; the table sees the deck you choose as its deck privacy allows.</p>
            {brought.unknown.length > 0 && (
              <p className="pl-warn" data-testid="brought-unknown">
                <WarnGlyph />This table's card database couldn't take {brought.unknown.length === 1 ? "a card" : `${brought.unknown.length} cards`} from {brought.from ?? "your computer"}:{" "}
                {brought.unknown.slice(0, 8).map((u) => `${u.name} (${u.why})`).join("; ")}. They play as text proxies.
              </p>
            )}
            {brought.decks.map((d, i) => (
              <button key={i} className="deck-pick brought-pick" disabled={busy} onClick={() => void submit({ name: d.name, text: d.text }, keepBrought)}>
                <span className="brought-art" aria-hidden>{d.cover_id ? <CommanderArt id={d.cover_id} /> : <CommanderArt back />}</span>
                <b>{d.name}</b>
                <span className="hint">{d.commanders.join(" & ") || "Deck list"}</span>
              </button>
            ))}
            <label className="row-check brought-keep">
              <input type="checkbox" checked={keepBrought} onChange={(e) => setKeepBrought(e.target.checked)} />
              <span>Also keep the one I choose in My decks on this browser</span>
            </label>
          </div>
        )}
        {source === "table" && hostDecks && (
          <div className="deck-pick-list">
            {hostDecks.length === 0 && <p className="hint">No decks in this computer's library.</p>}
            {hostDecks.map((d) => (
              <button key={d.id} className="deck-pick" disabled={busy} onClick={() => void submit({ deck_id: d.id }, false)}>
                <b>{d.name}</b>
                <span className="hint">{d.commanders.join(" & ") || d.format}</span>
                <ColorPips colors={d.color_identity} />
              </button>
            ))}
          </div>
        )}
        {source === "mine" && (
          <div className="deck-pick-list">
            {/* the decks first; where they live and how they travel behind the "?" */}
            <div className="my-decks-where">
              <p className="hint" data-testid="my-decks-address">Saved in this browser for <b>{window.location.host}</b>.</p>
              <details className="my-decks-help">
                <summary aria-label="About My decks" title="About My decks">?</summary>
                <div className="my-decks-help-text">
                  <p>Import decks here while online: their lists are saved on this device and sent as your private collection when you choose one. Reusing them at a table needs no Internet.</p>
                  <p>Another address (another host, or this one after its address changes) has its own list: Export My decks to carry them there, and import the file at the new address, offline.</p>
                </div>
              </details>
              {saved.length > 0 && <ExportMyDecks disabled={busy} />}
            </div>
            {saved.length === 0 && <p className="hint">No personal decks saved yet.</p>}
            {saved.map((d) => (
              <div key={d.id} className="deck-pick-row">
                <button className="deck-pick" disabled={busy} onClick={() => void submit(d.body, true)}>
                  <b>{d.name}</b>
                  <span className="hint">{d.commanders.join(" & ") || (d.body.archidekt ? "Archidekt" : "Deck list")}</span>
                </button>
                <button className="tt-icon" title="Forget this deck" aria-label={`Forget ${d.name}`} onClick={() => { forgetMyDeck(d.id); void savedChanged(); }}>✕</button>
              </div>
            ))}
            <details className="my-decks-add" open={addOpen}>
              <summary>Add decks to My decks</summary>
              <PersonalDeckImports gameId={gameId} onSaved={savedChanged} disabled={busy} onBusyChange={setBusy} />
            </details>
          </div>
        )}
        {source === "archidekt" && (
          <form className="deck-form" onSubmit={(e) => { e.preventDefault(); void submit({ archidekt: url.trim() }, true); }}>
            <label className="field">Archidekt deck URL
              <input autoFocus value={url} maxLength={300} placeholder="https://archidekt.com/decks/123456/…" onChange={(e) => setUrl(e.target.value)} />
            </label>
            <p className="hint">The host computer fetches the public deck once; the game itself never needs Archidekt.</p>
            <button className="tt-btn brass" type="submit" disabled={busy || !url.trim()}>{busy ? "Fetching…" : "Use this deck"}</button>
          </form>
        )}
        {source === "paste" && (
          <form className="deck-form" onSubmit={(e) => { e.preventDefault(); void submit({ text, name: name.trim() || undefined }, true); }}>
            <label className="field">Deck name<input value={name} maxLength={120} onChange={(e) => setName(e.target.value)} placeholder="Optional" /></label>
            <label className="field">Deck list
              <textarea autoFocus rows={12} value={text} onChange={(e) => setText(e.target.value)} data-testid="deck-text"
                placeholder={"Commander\n1 Atraxa, Praetors' Voice\nDeck\n1 Sol Ring\n…\n\nMoxfield, Archidekt, MTGGoldfish, Arena/MTGO and plain lists work."} />
            </label>
            <button className="tt-btn brass" type="submit" disabled={busy || !text.trim()} data-testid="use-deck">{busy ? "Checking…" : "Use this deck"}</button>
          </form>
        )}
        {source === "file" && (
          <div className="deck-form">
            <input ref={fileInput} type="file" accept=".txt,.dec,.dek,.json,.csv,text/plain,application/json" hidden
              onChange={(e) => { const f = e.target.files?.[0]; if (f) void readFile(f); e.target.value = ""; }} />
            <button className="tt-btn" onClick={() => fileInput.current?.click()}>Choose a file…</button>
            <p className="hint">A deck list (.txt, .dec) or an Archidekt export (.json). The file is read here in your browser and only its text is sent.</p>
            {file && (
              <>
                <div>Selected: <b>{file.name}</b></div>
                <button className="tt-btn brass" disabled={busy} onClick={() => void submit(file.body, true)}>{busy ? "Checking…" : "Use this deck"}</button>
              </>
            )}
          </div>
        )}
      </div>
    </Modal>
  );
}

/** A setting the table's choice fixes (Sandbox's automation, a cEDH match's mulligan and turn order): the value with a padlock, and why. */
function LockedField({ id, label, value, testId, why }: { id: string; label: string; value: string; testId: string; why: string }) {
  return (
    <div className="field locked-field">
      <span id={`${id}-label`}>{label}</span>
      <span className="locked-value" data-testid={testId} title={why} aria-labelledby={`${id}-label`} aria-describedby={`${id}-why`}>
        <Icon name="lock" size={14} label="Locked" />{value}
      </span>
      <span className="hint" id={`${id}-why`}>{why}</span>
    </div>
  );
}

function SettingsDialog({ lobby, onClose, onSaved }: { lobby: LobbyView; onClose: () => void; onSaved: (l: LobbyView) => void }) {
  const [draft, setDraft] = useState<LobbySettings>(lobby.settings);
  const [busy, setBusy] = useState(false);
  const minSeats = useMemo(() => Math.max(1, ...lobby.seats.filter((s) => s.claimed).map((s) => Number(s.id.slice(1)))), [lobby.seats]);
  const set = (patch: Partial<LobbySettings>) => setDraft((d) => ({ ...d, ...patch }));
  const configurable = CONFIGURABLE_RULES.has(draft.mulligan_rule);
  const chooseRule = (rule: string) =>
    set({ mulligan_rule: rule, mulligan_policy: CONFIGURABLE_RULES.has(rule) ? (lobby.settings.mulligan_rule === rule && lobby.settings.mulligan_policy) || draftPolicy(rule) : null });
  const save = async () => {
    setBusy(true);
    try {
      if (configurable && draft.mulligan_policy) rememberPolicy(draft.mulligan_rule, draft.mulligan_policy);
      onSaved(await updateLobbySettings(lobby.game.id, draft));
      onClose();
    } catch (e) {
      toastError(e);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Modal title="Table settings" onClose={onClose} footer={
      <>
        <span className="hint">Changing the rules asks everyone to confirm Ready again.</span>
        <span className="spacer" />
        <button className="tt-btn" onClick={onClose}>Cancel</button>
        <button className="tt-btn brass" disabled={busy} onClick={() => void save()}>Save</button>
      </>
    }>
      <div className="settings-grid lobby-settings">
        <fieldset className="field fmt-field">
          <legend>Format</legend>
          <div className="fmt-choice" role="radiogroup" aria-label="Format" data-testid="lobby-format-choice">
            {TABLE_FORMATS.map((f) => (
              <label key={f.id} className={`fmt-opt ${draft.format === f.id ? "on" : ""}`}>
                <input type="radio" name="lobby-format" value={f.id} checked={draft.format === f.id} data-testid={`lobby-format-${f.id}`}
                  onChange={() => set(f.id === "sandbox" ? { format: f.id, automation: "off", cedh: false }
                    : { format: f.id, automation: isSandbox(draft.format) ? "full" : draft.automation })} />
                <span className="fmt-icon"><Icon name={f.icon} size={20} /></span>
                <span className="fmt-text"><b>{f.name}</b><span>{f.lines.map((l) => <span key={l} className="fmt-line">{l}</span>)}</span></span>
              </label>
            ))}
          </div>
        </fieldset>
        {!isSandbox(draft.format) && (
          <CedhSetting value={!!draft.cedh} onChange={(v) => set(v.cedh
            ? { ...v, mulligan_rule: "commander_london", mulligan_policy: null, ...clockPatch(draft.clock, { on: true }) }
            : v)} />
        )}
        <label className="field">Table name<input value={draft.name} maxLength={80} onChange={(e) => set({ name: e.target.value })} /></label>
        <label className="field">Seats
          <select value={draft.seats} onChange={(e) => set({ seats: Number(e.target.value) })}>
            {[1, 2, 3, 4, 5, 6].filter((n) => n >= minSeats).map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </label>
        <label className="field">Starting life
          <input type="number" min={1} value={draft.starting_life ?? ""} placeholder="40"
            onChange={(e) => set({ starting_life: e.target.value ? Number(e.target.value) : null })} />
        </label>
        <label className="field">Deck privacy
          <select value={draft.deck_privacy} onChange={(e) => set({ deck_privacy: e.target.value as LobbySettings["deck_privacy"] })}>
            {(["private", "commander_only", "public"] as const).map((p) => <option key={p} value={p}>{DECK_PRIVACY_LABEL[p]}</option>)}
          </select>
          <span className="hint">{DECK_PRIVACY_HINT[draft.deck_privacy]}</span>
        </label>
        {draft.cedh ? (
          <LockedField id="lobby-mull" label="Mulligan" value="Commander London" testId="lobby-mulligan-locked" why={CEDH_LOCK} />
        ) : (
          <label className="field">Mulligan
            <select value={draft.mulligan_rule} onChange={(e) => chooseRule(e.target.value)} data-testid="mulligan-rule">
              {MULLIGAN_RULES.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
        )}
        {isSandbox(draft.format) ? (
          <LockedField id="lobby-auto" label="Automation" value="Off" testId="lobby-automation-locked" why={SANDBOX_LOCK} />
        ) : (
          <label className="field">Automation
            <select data-testid="lobby-automation" value={draft.automation ?? "off"} onChange={(e) => set({ automation: e.target.value as LobbySettings["automation"] })}>
              {(["off", "assisted", "full"] as const).map((lv) => <option key={lv} value={lv}>{AUTOMATION_NAME[lv]}</option>)}
            </select>
            <span className="hint">{AUTOMATION_HINT[draft.automation ?? "off"]}</span>
          </label>
        )}
        {draft.cedh ? (
          <LockedField id="lobby-order" label="First player" value="d20: highest goes first" testId="lobby-turn-order-locked" why={CEDH_LOCK} />
        ) : (
          <label className="field">First player
            <select data-testid="lobby-turn-order" value={draft.turn_order ?? "pod"} onChange={(e) => set({ turn_order: e.target.value as LobbySettings["turn_order"] })}>
              {(["pod", "random", "seats"] as const).map((m) => <option key={m} value={m}>{MODE_NAME[m]}</option>)}
            </select>
            <span className="hint">{TURN_ORDER_HINT[draft.turn_order ?? "pod"]}</span>
          </label>
        )}
        <label className="field">Response helper
          <select value={draft.priority_helper} onChange={(e) => set({ priority_helper: e.target.value as LobbySettings["priority_helper"] })}>
            <option value="simple">On</option>
            <option value="off">Off</option>
          </select>
          <span className="hint">{draft.priority_helper === "simple" ? "Asks the table before resolving or moving on (with automation off)." : "Nobody is asked: play moves on."}</span>
        </label>
        <TablePermissionsSetting value={draft.card_permissions} onChange={(v) => set({ card_permissions: v })} />
        <PlanechaseSetting value={draft} onChange={set} />
        {!isSandbox(draft.format) && <TurnClockSetting value={draft.clock} onChange={set} locked={!!draft.cedh} />}
      </div>
      {configurable && draft.mulligan_policy && (
        <>
          <h3 className="mull-editor-title">Define “{draft.mulligan_policy.display_name}”</h3>
          <p className="hint">Nothing about this rule is assumed — set each part the way your pod plays it.</p>
          <MulliganEditor value={draft.mulligan_policy} onChange={(p) => set({ mulligan_policy: p })} />
        </>
      )}
    </Modal>
  );
}
