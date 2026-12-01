import { createElement } from "react";
import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { CedhChip } from "./CedhChip";
import { CEDH_TITLE } from "./cedh";

describe("CedhChip", () => {
  it("is the word cEDH, focusable, titled with the server's summary", () => {
    const html = renderToStaticMarkup(createElement(CedhChip));
    expect(html).toContain("cEDH</span>");
    expect(html).toContain('tabindex="0"');
    expect(html).toContain(`title="${CEDH_TITLE}"`);
    expect(html).toContain(`aria-label="${CEDH_TITLE}"`);
    expect(CEDH_TITLE).toBe("cEDH match: d20 turn order, Commander London mulligan, no take-backs, turn clock on");
  });
});
