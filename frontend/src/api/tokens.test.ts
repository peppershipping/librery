import { beforeEach, describe, expect, it } from "vitest";
import { tokenStorage } from "./tokens";

describe("tokenStorage", () => {
  beforeEach(() => localStorage.clear());

  it("сохраняет и читает пару токенов", () => {
    tokenStorage.set({ access_token: "a", refresh_token: "r" });
    expect(tokenStorage.getAccess()).toBe("a");
    expect(tokenStorage.getRefresh()).toBe("r");
  });

  it("очищает токены при выходе", () => {
    tokenStorage.set({ access_token: "a", refresh_token: "r" });
    tokenStorage.clear();
    expect(tokenStorage.getAccess()).toBeNull();
    expect(tokenStorage.getRefresh()).toBeNull();
  });
});
