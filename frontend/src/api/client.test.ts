import { AxiosError } from "axios";
import { describe, expect, it } from "vitest";
import { getErrorMessage } from "./client";

function axiosError(init: { status?: number; data?: unknown; code?: string }) {
  const err = new AxiosError("fail", init.code);
  if (init.status) {
    err.response = { status: init.status, data: init.data, statusText: "", headers: {}, config: {} as never };
  }
  return err;
}

describe("getErrorMessage", () => {
  it("берёт detail из единого формата ошибок API", () => {
    expect(
      getErrorMessage(axiosError({ status: 409, data: { detail: "Эта книга уже есть в вашей библиотеке" } }))
    ).toBe("Эта книга уже есть в вашей библиотеке");
  });

  it("сообщает о таймауте", () => {
    expect(getErrorMessage(axiosError({ code: "ECONNABORTED" }))).toBe(
      "Превышено время ожидания ответа сервера"
    );
  });

  it("сообщает о сетевой ошибке, когда ответа нет", () => {
    expect(getErrorMessage(axiosError({ code: "ERR_NETWORK" }))).toMatch(/Нет связи с сервером/);
  });

  it("не раскрывает внутренние детали при 500 без detail", () => {
    expect(getErrorMessage(axiosError({ status: 500, data: "<html>trace</html>" }))).toBe(
      "Что-то пошло не так. Попробуйте ещё раз."
    );
  });

  it("обрабатывает неизвестные ошибки", () => {
    expect(getErrorMessage(new Error("boom"))).toBe("Что-то пошло не так. Попробуйте ещё раз.");
  });
});
