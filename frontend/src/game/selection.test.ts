import { describe, expect, it } from "vitest";
import { useGame } from "../state/gameStore";
import { tableMenu } from "./selection";

describe("the felt's right-click menu", () => {
  it("starts with the token route, which opens the Bag of Extras", () => {
    const [first] = tableMenu();
    expect(first).toMatchObject({ label: "Tokens, counters and dice…" });
    let opened: unknown[] = [];
    useGame.setState({ openDialog: (...a: unknown[]) => { opened = a; } } as never);
    (first as { onClick: () => void }).onClick();
    expect(opened).toEqual(["extras", null]);
  });
});
