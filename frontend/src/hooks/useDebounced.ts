import { useEffect, useState } from "react";

/** Значение, которое обновляется только после паузы в вводе (по умолчанию 300 мс) — чтобы не слать запрос на каждый символ. */
export function useDebounced<T>(value: T, delayMs = 300): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delayMs);
    return () => clearTimeout(timer);
  }, [value, delayMs]);
  return debounced;
}
