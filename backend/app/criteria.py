"""
Критерии оценки по виду литературы.

Оценка всегда состоит из трёх целых баллов 1–10, итог — их среднее. В БД они хранятся в колонках
plot / characters / style (структура из ТЗ не меняется), а их смысл зависит от books.kind:

  kind        plot                       characters              style
  fiction     Сюжет                      Персонажи               Язык и стиль
  scientific  Глубина и достоверность    Доступность изложения   Новизна
  applied     Практическая польза        Структура и подача      Актуальность
"""

BOOK_KINDS = ("fiction", "scientific", "applied")
DEFAULT_KIND = "fiction"

KIND_LABELS = {
    "fiction": "Художественная литература",
    "scientific": "Научная литература",
    "applied": "Прикладная литература",
}

CRITERIA_LABELS: dict[str, dict[str, str]] = {
    "fiction": {"plot": "Сюжет", "characters": "Персонажи", "style": "Язык и стиль"},
    "scientific": {"plot": "Глубина и достоверность", "characters": "Доступность изложения", "style": "Новизна"},
    "applied": {"plot": "Практическая польза", "characters": "Структура и подача", "style": "Актуальность"},
}


def criteria_for(kind: str | None) -> dict[str, str]:
    return CRITERIA_LABELS.get(kind or DEFAULT_KIND, CRITERIA_LABELS[DEFAULT_KIND])
