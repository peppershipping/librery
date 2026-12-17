"""Условные GET-запросы: ответ 304 Not Modified вместо повторной отправки тех же данных."""

from fastapi import Request, Response

from .http_cache_core import cache_control, make_etag, matches


def conditional(request: Request, response: Response, data, *, max_age: int, is_public: bool) -> Response | None:
    """
    Выставляет ETag / Cache-Control / Vary. Если клиент уже имеет актуальную версию
    (If-None-Match совпал) — возвращает готовый ответ 304, иначе None.
    Vary: Authorization — один и тот же URL даёт разные ответы вошедшему и гостю.
    """
    etag = make_etag(data)
    headers = {"ETag": etag, "Cache-Control": cache_control(is_public, max_age), "Vary": "Authorization"}
    if matches(request.headers.get("if-none-match"), etag):
        return Response(status_code=304, headers=headers)
    response.headers.update(headers)
    return None
