import { useEffect } from "react";
import { GameScreen } from "../game/GameScreen";
import { PracticeBar } from "../game/PracticeBar";
import { TableNotice } from "../game/TableNotice";
import { seatToken } from "../services/games";
import { adoptSeatLink } from "../services/seatLink";
import { useGame } from "../state/gameStore";
import { LobbyScreen } from "./LobbyScreen";

export function GamePage({ id, viewer }: { id: string; viewer: string | null }) {
  useEffect(() => {
    adoptSeatLink(id);
    useGame.getState().connect(id, { token: seatToken(id), viewer });
    document.body.classList.add("in-game");
    return () => {
      useGame.getState().disconnect();
      document.body.classList.remove("in-game");
    };
  }, [id, viewer]);
  const lobby = useGame((s) => s.lobby);
  const view = useGame((s) => s.view);
  const status = useGame((s) => s.status);
  const detail = useGame((s) => s.statusDetail);
  const name = view?.game.name ?? lobby?.settings.name;
  useEffect(() => {
    if (!name) return;
    const was = document.title;
    document.title = `${name} · Fyodor`;
    return () => { document.title = was; };
  }, [name]);
  // the store starts "closed" with no reason, so the reason is what marks a table that cannot be opened
  if (status === "closed" && detail) return <TableNotice id={id} reason={detail} />;
  if (lobby && !view) return <LobbyScreen lobby={lobby} />;
  return (
    <>
      <GameScreen />
      <PracticeBar id={id} />
    </>
  );
}
