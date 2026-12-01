import { Icon } from "../components/Icon";
import { CEDH_TITLE } from "./cedh";

/** -- cEDH match -- the badge every viewer sees on a cEDH table (the lobby header; styled with the shared chip, lobby.css). */
export function CedhChip() {
  return (
    <span className="cedh-chip" tabIndex={0} title={CEDH_TITLE} aria-label={CEDH_TITLE}>
      <Icon name="crown" size={15} />cEDH
    </span>
  );
}
