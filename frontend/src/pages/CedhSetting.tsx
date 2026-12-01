import type { LobbySettings } from "../types/game";

const HINT =
  "d20 picks the first player, Commander London mulligan, no take-backs (no undo, redo, restore or hand save), turn clock on. " +
  "Locked once the game starts; you can switch it off between games.";

/**
 * -- cEDH match -- the lobby's switch (self-contained like PlanechaseSetting). The server pins what it fixes: turning it on
 * sets the Commander London mulligan and keeps the turn clock on (the settings dialog mirrors that in its draft).
 */
export function CedhSetting({ value, onChange }: { value: boolean; onChange: (v: Pick<LobbySettings, "cedh">) => void }) {
  return (
    <div className="field cedh-field">
      <label className="inline">
        <input type="checkbox" checked={value} data-testid="lobby-cedh" aria-describedby="lobby-cedh-why"
          onChange={(e) => onChange({ cedh: e.target.checked })} /> cEDH match
      </label>
      <span className="hint" id="lobby-cedh-why">{HINT}</span>
    </div>
  );
}
