import { useEffect, useRef } from "react";
import { inviteCodeKey } from "../pages/lanBits";
import { SEAT_REFUSED } from "../services/gameSocket";
import { forgetSeat, stored } from "../services/games";

/** A table that cannot be opened (closed, missing, or refusing this seat): the server's sentence and a way on. */
export function TableNotice({ id, reason }: { id: string; reason: string }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);
  const refused = reason === SEAT_REFUSED;
  const code = refused ? stored(inviteCodeKey(id)) : null;
  const joinAgain = () => {
    forgetSeat(id); // only here: a table the host has not loaded yet also refuses, and the token may work again later
    window.location.hash = `#/play?code=${encodeURIComponent(code!)}&join=1`;
  };
  return (
    <div className="page">
      <section className="notice table-notice">
        <a className="back-link" href="#/play" aria-label="Back to Play">← Play</a>
        <h1 ref={heading} tabIndex={-1}>Can't open this table</h1>
        <p>{reason}</p>
        {refused && !code && <p className="page-sub">Ask the host for the room code or a new link.</p>}
        <div className="table-notice-actions">
          <a className="tt-btn brass" href="#/play">Back to Play</a>
          {code && <button className="tt-btn" onClick={joinAgain}>Join again</button>}
        </div>
      </section>
    </div>
  );
}
