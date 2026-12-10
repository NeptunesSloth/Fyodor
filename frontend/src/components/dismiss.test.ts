import { describe, expect, it, vi } from "vitest";

// the module adds its Escape listener to window as it loads; node has no window, so a bare EventTarget stands in
const win = new EventTarget();
vi.stubGlobal("window", win);
const { closeTop, pushLayer } = await import("./dismiss");

const escape = () => {
  const e = Object.assign(new Event("keydown", { cancelable: true }), { key: "Escape" });
  win.dispatchEvent(e);
  return e;
};

describe("dismiss: one Escape closes one layer", () => {
  it("two layers and one closeTop() closes only the newer one", () => {
    const older = vi.fn();
    const newer = vi.fn();
    const offOlder = pushLayer(older);
    const offNewer = pushLayer(newer);
    expect(closeTop()).toBe(true);
    expect(newer).toHaveBeenCalledTimes(1);
    expect(older).not.toHaveBeenCalled();
    offNewer();
    offOlder();
  });

  it("removing the older layer first still leaves the newer one on top", () => {
    const older = vi.fn();
    const newer = vi.fn();
    const offOlder = pushLayer(older);
    const offNewer = pushLayer(newer);
    offOlder();
    expect(closeTop()).toBe(true);
    expect(newer).toHaveBeenCalledTimes(1);
    expect(older).not.toHaveBeenCalled();
    offNewer();
    expect(closeTop()).toBe(false);
  });

  it("closeTop() with no layer returns false", () => {
    expect(closeTop()).toBe(false);
  });

  it("Escape with a layer open closes it and stops there; with none open the key goes on to the table's listeners", () => {
    const table = vi.fn();
    win.addEventListener("keydown", table);
    const close = vi.fn();
    const off = pushLayer(close);
    expect(escape().defaultPrevented).toBe(true);
    expect(close).toHaveBeenCalledTimes(1);
    expect(table).not.toHaveBeenCalled();
    off();
    expect(escape().defaultPrevented).toBe(false);
    expect(table).toHaveBeenCalledTimes(1);
    win.removeEventListener("keydown", table);
  });

  it("another key is never taken, even with a layer open", () => {
    const table = vi.fn();
    win.addEventListener("keydown", table);
    const close = vi.fn();
    const off = pushLayer(close);
    win.dispatchEvent(Object.assign(new Event("keydown", { cancelable: true }), { key: "Enter" }));
    expect(close).not.toHaveBeenCalled();
    expect(table).toHaveBeenCalledTimes(1);
    off();
    win.removeEventListener("keydown", table);
  });
});
