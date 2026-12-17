"""
Защита от подбора пароля (brute-force) — ТЗ №20, п. 5.4.

Два уровня поверх общего rate limiting по IP:
  * пара (имя пользователя, IP): 5 неудач за 15 минут — блокировка этой пары. Так злоумышленник
    не может заблокировать чужую учётную запись, подбирая пароль со своего адреса;
  * имя пользователя со всех IP: 20 неудач за 15 минут — защита от распределённого подбора.
Счётчики хранятся в Redis (если настроен), иначе — в памяти процесса. Ответ при блокировке
не зависит от того, существует ли такой пользователь.
"""

from fastapi import HTTPException

from . import cache
from .config import get_settings
from .lockout_core import FailureCounter

_memory = FailureCounter()


def reset_memory() -> None:  # используется в тестах
    _memory.reset()


def _keys(username: str, ip: str) -> tuple[str, str]:
    name = username.strip().lower()[:254]
    return f"lock:pair:{name}:{ip}", f"lock:acct:{name}"


def _count(key: str, window: int) -> int:
    value = cache.get_count(key)
    return value if value is not None else _memory.count(key, window)


def check(username: str, ip: str) -> None:
    """Вызывать ДО проверки пароля: при блокировке пароль даже не сверяется."""
    s = get_settings()
    if not s.lockout_enabled:
        return
    pair, account = _keys(username, ip)
    w = s.lockout_window_seconds
    if _count(pair, w) >= s.lockout_max_failures or _count(account, w) >= s.lockout_max_failures_account:
        raise HTTPException(
            status_code=429,
            detail="Слишком много неудачных попыток входа. Повторите попытку позже.",
            headers={"Retry-After": str(w)},
        )


def register_failure(username: str, ip: str) -> None:
    s = get_settings()
    if not s.lockout_enabled:
        return
    for key in _keys(username, ip):
        if cache.incr_with_ttl(key, s.lockout_window_seconds) is None:  # Redis недоступен
            _memory.add(key, s.lockout_window_seconds)


def clear(username: str, ip: str) -> None:
    """Успешный вход снимает счётчик пары (счётчик по имени пользователя истечёт сам)."""
    pair, _ = _keys(username, ip)
    _memory.clear(pair)
    cache.delete_key(pair)
