import { describe, expect, it } from "vitest";
import { answerPrompt, askConfirm, askText } from "./Prompt";

describe("askConfirm", () => {
  it("resolves true on confirm and false on cancel", async () => {
    const yes = askConfirm("Close this table?", { confirm: "Close table" });
    answerPrompt("");
    await expect(yes).resolves.toBe(true);
    const no = askConfirm("Delete this deck?", { danger: true });
    answerPrompt(null);
    await expect(no).resolves.toBe(false);
  });

  it("askText still answers with what was typed, or null on cancel", async () => {
    const typed = askText("Room password", "", { password: true, confirm: "Join" });
    answerPrompt("hunter2");
    await expect(typed).resolves.toBe("hunter2");
    const cancelled = askText("Snapshot name");
    answerPrompt(null);
    await expect(cancelled).resolves.toBeNull();
  });

  it("asking while a prompt is open cancels the open one: its caller is not left waiting", async () => {
    const first = askText("Snapshot name");
    const second = askConfirm("Restore this snapshot?");
    answerPrompt("");
    await expect(second).resolves.toBe(true);
    await expect(Promise.race([first, Promise.resolve("still waiting")])).resolves.toBeNull();
  });
});
