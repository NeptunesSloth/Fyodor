/** A pile's name as its owner's: "Your library (99)", "Bob's graveyard (7)", "Bob's command zone" (counts are public). */
export function pileTitle(player: string, me: string, name: string, zone: string, count: number | null): string {
  const whose = player === me ? "Your" : `${name}'s`;
  return `${whose} ${zone === "command" ? "command zone" : zone}${count === null || zone === "command" ? "" : ` (${count})`}`;
}
