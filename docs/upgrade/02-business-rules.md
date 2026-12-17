# №18. Серверная логика и бизнес-правила

Каждое правило закреплено в коде (колонка «Где») и покрыто тестом (колонка «Тест»). Нарушение любого правила возвращает ошибку в едином формате `{"detail": "..."}` и не оставляет полузаписанных данных (транзакция откатывается).

## Учётные записи и вход
| № | Правило | Где | Тест |
|---|---|---|---|
| R1 | Имя пользователя 3–50 символов: буквы, цифры, `. _ -`; уникально без учёта регистра | `schemas.UserCreate`, `routers/auth.register` | `test_duplicate_username_and_email_give_409` |
| R2 | E-mail уникален; хранится в нижнем регистре | `schemas.UserCreate`, `auth.register` | то же |
| R3 | Пароль 8–128 символов, есть буквы и цифры, нет в списке слабых, не содержит имени пользователя | `schemas.UserCreate` | `test_weak_passwords_are_rejected` |
| R4 | Роль задаёт только сервер; клиент передать `role` не может | `auth.register` (`ROLE_USER`) | `test_client_cannot_choose_own_role` |
| R5 | Вход по имени пользователя или e-mail; ответ на неверный логин и неверный пароль одинаков | `auth._authenticate` | `test_login_success_and_failures` |
| R6 | 5 неудач за 15 мин с одного IP для одного имени (и 20 с любых IP) → блокировка 429 | `lockout.py` | `test_brute_force_triggers_temporary_lockout` |
| R7 | Access-токен 15 мин; refresh 7 дней, хранится хешем; при обновлении старый отзывается; повторное предъявление отозванного отзывает все | `security.py`, `auth.refresh` | `test_refresh_rotates_tokens_and_detects_reuse` |

## Каталог
| № | Правило | Где | Тест |
|---|---|---|---|
| R8 | Книги создаёт только admin (иначе 403, без токена 401) | `deps.require_admin` | `test_only_admin_can_create_books` |
| R9 | Книга с тем же названием и тем же набором авторов не создаётся повторно (409) | `services/books.create_book` | `test_duplicate_book_gives_409` |
| R10 | `limit` 1–100 (по умолчанию 20), `offset` ≥ 0, сортировка только из белого списка, год 1–2100 | `routers/books.catalog_params` | `test_invalid_pagination_and_sort_parameters_give_422` |
| R11 | Поиск: полнотекстовый (название, авторы, жанры, описание) плюс подстрока; пустой результат — не ошибка | `services/books.search_books` | `test_search_by_title_author_genre_year_and_description` |

## Личная библиотека
| № | Правило | Где | Тест |
|---|---|---|---|
| R12 | Книга добавляется один раз (409 при повторе, в том числе при гонке запросов — UNIQUE) | `routers/library.add_to_library` | `test_add_book_to_library_and_reject_duplicates` |
| R13 | Статусы: `want_to_read`, `in_progress`, `read`; другое значение — 422 | `schemas.LibraryCreate/Update` | `test_status_can_be_changed_and_validated` |
| R14 | Чужая запись недоступна и неотличима от несуществующей (404) | `library._load_entry` | `test_other_users_entries_are_not_accessible` |
| R15 | Удаление из библиотеки удаляет оценку, но не книгу каталога | `library.delete_entry` | `test_delete_removes_only_the_personal_entry` |

## Оценки
| № | Правило | Где | Тест |
|---|---|---|---|
| R16 | Оценить можно только книгу из своей библиотеки (404) и только со статусом «Прочитано» (409) | `routers/ratings._entry/_require_read` | `test_rating_is_forbidden_until_book_is_read` |
| R17 | Критерии — целые 1–10 (дробные, строки и `true` отклоняются) | `schemas.Score` (strict) | `test_rating_values_must_be_integers_1_to_10` |
| R18 | Итог = (сюжет + персонажи + стиль) / 3, до одного знака, округление «вверх» от .05 | `services/ratings.py` + триггер БД | `test_total_is_rounded_mean`, `test_total_is_computed_by_database_trigger_too` |
| R19 | `POST` создаёт (201) или заменяет (200) оценку; `PATCH` меняет часть критериев (нет оценки — 404) | `ratings.put_rating/patch_rating` | `test_total_is_mean_of_three_criteria_rounded_to_one_decimal` |
| R20 | Любое изменение оценки попадает в журнал с автором изменения | триггер `audit_rating_change`, `ratings._audit_user` | `test_rating_changes_are_audited_with_user_id` |

## Рекомендации
| № | Правило | Где | Тест |
|---|---|---|---|
| R21 | Персональная подборка — от 3 оценок; раньше — сообщение и популярные книги | `services/recommender.build_page` | `test_fewer_than_three_ratings_...` |
| R22 | Книги из библиотеки и с отзывом «не полезно» не рекомендуются | `recommender._excluded_ids` | `test_not_helpful_book_is_not_recommended_again` |
| R23 | Оценки ≥ 7 притягивают профиль, ≤ 4 отталкивают (штраф 0,5) | `recommender_engine.py` | `test_unit_recommender.py` (запускается без БД) |
| R24 | Отзыв можно оставить только на свою рекомендацию (иначе 404) | `routers/recommendations` | `test_feedback_on_foreign_recommendation_is_rejected` |
| R25 | Сбой языковой модели не блокирует подборку | `services/llm.py` | `test_llm_failure_does_not_break_recommendations` |

## Защита на уровне логики
Лимит 100 запросов/мин на IP (10 — для входа/регистрации), параметризованные запросы, проверка владельца в каждом запросе к личным данным, ошибки без внутренних подробностей — см. `06-security.md`.

## Тестирование
* **Модульные** (30 проверок, запускаются без БД): оценка, перевод ошибок, лимиты, блокировка, ETag, ядро рекомендаций — **запущены и пройдены**.
* **Интеграционные** (PostgreSQL): `tests/test_api_*.py` — **написаны, не запускались** в среде разработки. Команда запуска — в `README.md`.
