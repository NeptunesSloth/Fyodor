import { expect, it, vi } from "vitest";
import type { CardData } from "../types/cards";

const getCardsBatch = vi.hoisted(() => vi.fn());
vi.mock("../services/cards", () => ({ getCardsBatch }));

import { refreshImageless, requestCards, useCardCache } from "./cardCache";

const card = (id: string, has_image: boolean) => ({ id, name: id, has_image }) as CardData;

it("asks again about a card whose answer was on its way when art arrived", async () => {
  // the lobby asks about a brought commander; the table's "art" message lands before the answer, which was made before the art
  let answer!: (cards: Record<string, CardData>) => void;
  getCardsBatch.mockReturnValueOnce(new Promise((resolve) => (answer = resolve)));
  getCardsBatch.mockResolvedValueOnce({ a: card("a", true), b: card("b", false) });
  requestCards(["a", "b", "c"]);
  await Promise.resolve(); // (the request is sent)
  refreshImageless();
  answer({ a: card("a", false), b: card("b", false), c: card("c", true) });
  await vi.waitFor(() => expect(useCardCache.getState().cards.a?.has_image).toBe(true));
  // once, and only the cards that came back as proxies
  expect(getCardsBatch.mock.calls).toEqual([[["a", "b", "c"]], [["a", "b"]]]);
  await new Promise((resolve) => setTimeout(resolve, 0));
  expect(getCardsBatch).toHaveBeenCalledTimes(2); // (still without art afterwards: the half-minute recheck's, not a loop)
});
