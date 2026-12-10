import { useEffect, useId, useMemo, useRef, useState } from "react";
import { perspective, playerName, useGame } from "../state/gameStore";
import { SPECTATOR, type GameView, type MulliganPolicy, type PregameSeat } from "../types/game";
import { send } from "./actions";
import { GameCardFace } from "./GameCardFace";
import { useHoverCard } from "./hoverCard";
import { useCardCache } from "../state/cardCache";
import { openingCheck } from "./openingCheck";
import { askConfirm } from "../components/Prompt";
import { trapTab } from "../components/Modal";
import "./ease.css";

const toBottom = (policy: MulliganPolicy, mulligans: number) => (policy.keep_bottom ?? 0) + Math.max(0, mulligans - policy.free_mulligans) * policy.cards_to_bottom;

/** "Click the card to put on the bottom" / "Click the 2 cards to put on the bottom" (playtest: "Click the 1 cards"). */
const clickBottom = (n: number) => (n === 1 ? "Click the card to put on the bottom" : `Click the ${n} cards to put on the bottom`);

const nameOf = (card: GameView["cards"][string] | undefined): string => (card && "name" in card && card.name ? card.name : "Exile hand");

function describe(seat: PregameSeat): string {
  if (seat.status === "kept") return seat.to_bottom ? "Kept" : `Kept ${seat.kept ?? ""}`.trim();
  if (seat.status === "bottoming") return `Choosing ${seat.to_bottom} for the bottom`;
  return seat.mulligans ? `Deciding · ${seat.mulligans} mulligan${seat.mulligans > 1 ? "s" : ""}` : "Deciding";
}

/**
 * Opening hands: keep or mulligan, then choose exactly N cards for the bottom. Every player
 * decides at the same time; the game proper starts when all have kept (or the host overrides).
 */
export function MulliganOverlay() {
  const view = useGame((s) => s.view);
  const actingAs = useGame((s) => s.actingAs);
  const [collapsed, setCollapsed] = useState(() => view?.viewer === SPECTATOR); // a watcher has nothing to decide: the pill
  const panel = useRef<HTMLDivElement>(null);
  const titleId = useId();
  if (!view?.pregame || view.pregame.finished || view.game.result_id) return null; // (a game ended during opening hands: nothing to keep)
  const policy = view.game.settings.mulligan;
  if (!policy) return null;
  const me = perspective(view, actingAs);
  const mySeat = view.viewer === SPECTATOR ? undefined : view.pregame.seats[me];
  const isHost = view.game.mode === "local" || view.game.host_seat === view.viewer;
  // (a solo table has no one else to wait for: no "Everyone decides" and no Start now)
  const people = Object.keys(view.pregame.seats).filter((pid) => { const p = view.players.find((x) => x.id === pid); return p && !p.dummy && !p.bot; });

  if (collapsed) {
    return (
      <button className="mull-pill tt-btn" onClick={() => setCollapsed(false)} data-testid="mulligan-reopen">
        Opening hands · {mySeat ? describe(mySeat) : "in progress"}
      </button>
    );
  }
  return (
    <div className="mull-overlay" data-testid="mulligan">
      {/* Escape hides it (a React handler, not the dismiss stack: the intro's capture listener keeps Escape while it plays) */}
      <div ref={panel} className="mull-panel" role="dialog" aria-modal="true" aria-labelledby={titleId}
        onKeyDown={(e) => {
          if (e.key === "Escape") { e.stopPropagation(); setCollapsed(true); } else trapTab(e, panel.current);
        }}>
        <header className="mull-head">
          <div>
            <h2 id={titleId}>Opening hand</h2>
            <span className="hint">{policy.display_name}{policy.keep_bottom ? ` · draw ${policy.starting_hand_size}, keep ${policy.starting_hand_size - policy.keep_bottom}` : ""}{policy.free_mulligans ? ` · first ${policy.free_mulligans > 1 ? `${policy.free_mulligans} mulligans are` : "mulligan is"} free` : ""}</span>
          </div>
          <span className="spacer" />
          <button className="tt-btn ghost" onClick={() => setCollapsed(true)} title="Look at the table">Hide</button>
        </header>
        {mySeat && <MyDecision view={view} me={me} seat={mySeat} policy={policy} />}
        <div className="mull-seats">
          {view.seat_order.map((pid) => {
            const seat = view.pregame!.seats[pid];
            // (-- sweep B -- a target dummy has no deck and no hand: "Kept 0" said nothing; it isn't listed)
            if (!seat || view.players.find((p) => p.id === pid)?.dummy) return null;
            return (
              <div key={pid} className={`mull-seat ${seat.status}`} data-testid={`mull-seat-${pid}`}>
                <b>{playerName(view, pid)}{mySeat && pid === me ? " (you)" : ""}</b>
                <span>{describe(seat)}</span>
              </div>
            );
          })}
        </div>
        {isHost && people.length > 1 && (
          <footer className="mull-foot">
            <span className="hint">Everyone decides at the same time. The game starts when all have kept.</span>
            <span className="spacer" />
            <button className="tt-btn" data-testid="mulligan-override" onClick={() => void askConfirm("Start the game now?", {
              body: "Anyone still deciding keeps the hand they hold.", confirm: "Start now",
            }).then((ok) => ok && send({ type: "mulligan_finish" }))}>Start now</button>
          </footer>
        )}
      </div>
    </div>
  );
}

/** -- mulligan helper -- my hand's lands, a mini curve and the colour check (openingCheck.ts): my own cards only. */
function HandCheck({ view, hand }: { view: GameView; hand: string[] }) {
  const cache = useCardCache((s) => s.cards);
  const cards = hand.map((id) => view.cards[id]).map((c) => (c && "card_id" in c && c.card_id ? cache[c.card_id] : undefined));
  if (!hand.length || cards.some((c) => !c)) return null; // (card data still loading)
  const { lands, curve, colors } = openingCheck(cards as NonNullable<(typeof cards)[number]>[]);
  const top = Math.max(1, ...curve);
  return (
    <div className="mull-check" data-testid="mull-check">
      <span className="mc-lands"><b>{lands}</b> {lands === 1 ? "land" : "lands"}</span>
      <span className="mc-curve" role="img" aria-label={`Spells by mana value: ${curve.map((n, i) => (n ? `${n} at ${i === 7 ? "7 or more" : i}` : "")).filter(Boolean).join(", ") || "none"}`}>
        {curve.map((n, i) => (
          <span key={i} className="mc-bar" title={`${n} spell${n === 1 ? "" : "s"} at mana value ${i === 7 ? "7+" : i}`}>
            {n > 0 && <small>{n}</small>}<i style={{ height: `${(n / top) * 18}px` }} />{i === 7 ? "7+" : i}
          </span>
        ))}
      </span>
      {colors.length > 0 && (
        <span className="mc-colors" aria-label={`Colours your spells need: ${colors.map((c) => `${c.color} ${c.ok ? "made by a land in hand" : "no land in hand makes it"}`).join(", ")}`}>
          {colors.map((c) => <span key={c.color}>{c.color} <span className={c.ok ? "mc-ok" : "mc-no"}>{c.ok ? "✓" : "✗"}</span></span>)}
        </span>
      )}
    </div>
  );
}

function MyDecision({ view, me, seat, policy }: { view: GameView; me: string; seat: PregameSeat; policy: MulliganPolicy }) {
  const hover = useHoverCard();
  const handKey = `${me}:hand`;
  const zone = view.zones[handKey];
  const hand = useMemo(() => (Array.isArray(zone) ? zone : []), [zone]);
  const [picked, setPicked] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  useEffect(() => setPicked((p) => p.filter((id) => hand.includes(id))), [hand]);
  useEffect(() => setPicked([]), [seat.status, seat.mulligans]);

  const act = async (action: Record<string, unknown>) => {
    setBusy(true);
    await send({ ...action, type: String(action.type) });
    setBusy(false);
  };
  const toggle = (id: string) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]));

  if (seat.status === "kept") {
    const waiting = Object.entries(view.pregame!.seats).filter(([, s]) => s.status !== "kept").map(([pid]) => playerName(view, pid));
    return <p className="mull-note">You kept {seat.kept} cards. Waiting for {waiting.join(", ") || "the table"}…</p>;
  }

  const bottoming = seat.status === "bottoming";
  const need = seat.to_bottom;
  const keepNow = hand.length - Math.min(hand.length, toBottom(policy, seat.mulligans));
  const bottomFirst = !bottoming && !policy.partial_hand_selection && keepNow < hand.length; // pick the bottom cards, then Keep: one step
  const selectable = bottoming || policy.partial_hand_selection || bottomFirst;
  const nextBottom = toBottom(policy, seat.mulligans + 1);
  const nextKeep = policy.draw_count - Math.min(policy.draw_count, nextBottom);
  const maxed = policy.max_mulligans != null && seat.mulligans >= policy.max_mulligans;
  const tooSmall = nextKeep < policy.minimum_hand_size;

  return (
    <div className="mull-mine">
      <p className="mull-note">
        {bottoming ? (
          <>Choose <b>exactly {need}</b> card{need > 1 ? "s" : ""} to put on the bottom of your library. The last one you pick goes to the very bottom.</>
        ) : seat.mulligans === 0 ? (
          keepNow < hand.length ? <>{clickBottom(hand.length - keepNow)}, then keep the other {keepNow}. Or take a mulligan.</>
          : <>Keep these {hand.length} or take a mulligan.</>
        ) : (
          <>Mulligan #{seat.mulligans}. {hand.length === keepNow ? `Keep ${hand.length}` : `${clickBottom(hand.length - keepNow)}, then keep`}, or go again.</>
        )}
        {!bottoming && policy.partial_hand_selection && <> Select cards to send back only those.</>}
      </p>
      <HandCheck view={view} hand={hand} />
      <div className="mull-hand">
        {hand.map((id) => {
          const card = view.cards[id];
          if (!card) return null;
          const order = picked.indexOf(id);
          return (
            <button
              key={id}
              className={`mull-card ${order >= 0 ? "picked" : ""}`}
              disabled={!selectable || busy}
              onClick={() => toggle(id)}
              {...hover(id)}
              data-testid="mull-card"
            >
              <GameCardFace card={card} />
              {order >= 0 && <span className="mull-order">{order + 1}</span>}
            </button>
          );
        })}
      </div>
      <div className="mull-actions">
        {bottoming ? (
          <>
            <span className={`mull-count ${picked.length === need ? "ok" : ""}`} data-testid="mull-count">Selected {picked.length} / {need}</span>
            <span className="spacer" />
            <button className="tt-btn ghost" disabled={!picked.length || busy} onClick={() => setPicked([])}>Clear</button>
            <button className="tt-btn brass" data-testid="mull-confirm" disabled={picked.length !== need || busy}
              onClick={() => void act({ type: "mulligan_bottom", card_ids: picked })}>
              Put {need} on the bottom
            </button>
          </>
        ) : (
          <>
            <button className="tt-btn" data-testid="mull-take" disabled={busy || maxed || tooSmall || policy.needs_definition || (bottomFirst && picked.length > 0)}
              title={policy.needs_definition ? "The host hasn't defined this mulligan rule yet" : maxed ? "No more mulligans" : tooSmall ? `Can't go below ${policy.minimum_hand_size}` : undefined}
              onClick={() => void act(picked.length && !bottomFirst ? { type: "mulligan_take", card_ids: picked } : { type: "mulligan_take" })}>
              {picked.length && !bottomFirst ? `Send back ${picked.length}` : "Mulligan"}
            </button>
            {(view.pregame?.mine?.powder ?? []).filter((id) => hand.includes(id)).map((id) => (
              // 103.5b: "any time you could mulligan" (Serum Powder): exile the hand and draw that many; not a mulligan
              <button key={id} className="tt-btn" data-testid="mull-powder" disabled={busy}
                title="Exile all the cards from your hand, then draw that many cards (not a mulligan)"
                onClick={() => void act({ type: "mulligan_powder", card_id: id })}>
                {nameOf(view.cards[id])}: exile hand, draw {hand.length}
              </button>
            ))}
            <span className="spacer" />
            {bottomFirst && <span className={`mull-count ${picked.length === hand.length - keepNow ? "ok" : ""}`}>Bottom {picked.length} / {hand.length - keepNow}</span>}
            <button className="tt-btn brass" data-testid="mull-keep" autoFocus /* (-- sweep B2 -- the keyboard starts here, not ~25 Tab stops away) */ disabled={busy || (bottomFirst ? picked.length !== hand.length - keepNow : picked.length > 0)}
              onClick={() => void (async () => {
                const chosen = picked;
                await act({ type: "mulligan_keep" });
                if (bottomFirst) await act({ type: "mulligan_bottom", card_ids: chosen });
              })()}>
              {bottomFirst ? `Keep ${keepNow}, bottom ${hand.length - keepNow}` : `Keep ${hand.length}`}
            </button>
          </>
        )}
      </div>
    </div>
  );
}
