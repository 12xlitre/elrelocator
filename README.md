# Bitrix24 Document Generator

Локальный прототип генерации PDF для смарт-процесса Bitrix24 `Документы / Заявления`.

## Что уже есть

- Смарт-процесс в Bitrix24: `Документы / Заявления`.
- `entityTypeId`: `1038`.
- Рабочие шаблоны:
  - `templates/MI_T.pdf`
  - `templates/MI-F.pdf`
  - `templates/MI_TIE_Шаблон.pdf`
  - `templates/RETA.pdf`
  - `templates/Declaración penales — копия.pdf`
  - `templates/ÓN DE ENTRADA EN TERRITORIO ESPAÑOL editable.pdf`
  - `templates/designacion-de-representante-2.pdf`
- Основной генератор: `scripts/generate_document.py`.
- Совместимая обертка для старого запуска RETA: `scripts/generate_reta.py`.

Скрипт читает карточку смарт-процесса из Bitrix24, маппит нормальные CRM-поля в технические поля PDF и сохраняет заполненный PDF.

## Быстрый запуск

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Заполнить `.env` реальным webhook клиента:

```bash
B24_WEBHOOK_URL=https://example.bitrix24.ru/rest/USER_ID/WEBHOOK_TOKEN/
B24_DOCUMENT_ENTITY_TYPE_ID=1038
B24_DOCUMENT_PDF_READY_STAGE_ID=DT1038_14:PDF_READY
B24_DOCUMENT_PDF_ERROR_STAGE_ID=DT1038_14:PDF_ERROR
```

Запуск генерации по типу документа из карточки:

```bash
set -a
. .env
set +a
python scripts/generate_document.py --item-id 2
```

Результат появится в:

```text
generated/<document>_item_2.pdf
```

Чтобы сразу добавить PDF в таймлайн карточки смарт-процесса:

```bash
python scripts/generate_document.py --item-id 2 --attach-timeline
```

Скрипт добавит комментарий в таймлайн `dynamic_1038` с PDF-вложением.
После успешного добавления PDF в таймлайн карточка переводится в стадию из `B24_DOCUMENT_PDF_READY_STAGE_ID`.
Если генерация завершилась ошибкой, карточка переводится в стадию из `B24_DOCUMENT_PDF_ERROR_STAGE_ID`.

Можно принудительно выбрать реализованный тип документа:

```bash
python scripts/generate_document.py --item-id 2 --doc-type "MI-T"
python scripts/generate_document.py --item-id 2 --doc-type "MI-F"
python scripts/generate_document.py --item-id 2 --doc-type "MI-TIE"
python scripts/generate_document.py --item-id 2 --doc-type RETA
python scripts/generate_document.py --item-id 2 --doc-type "Declaración penales"
python scripts/generate_document.py --item-id 2 --doc-type "Declaración entrada"
python scripts/generate_document.py --item-id 2 --doc-type "Designación representante"
```

## Как это должно работать на сервере клиента

Финальная схема:

```text
Bitrix24 -> робот/кнопка -> сервер клиента -> генератор PDF -> файл обратно в Bitrix24
```

На сервер клиента переносится:

- `app.py`
- `scripts/`
- `templates/`
- `requirements.txt`
- `.env.example`
- `README.md`

На сервере создается `.env` с реальным webhook, секретным ключом генератора и публичным HTTPS-адресом сервиса.
Сам webhook и секретный ключ не хранятся в репозитории.

## Текущий пользовательский сценарий

Пока это технический запуск:

1. Пользователь создает карточку в смарт-процессе `Документы / Заявления`.
2. Заполняет поля.
3. Технический пользователь запускает скрипт с `--item-id`.
4. PDF сохраняется в `generated/`.
5. При запуске с `--attach-timeline` PDF прикрепляется к таймлайну карточки документа.

Для рабочего сценария используйте HTTP-сервис ниже: его URL можно вставить в исходящий webhook/робот Bitrix24.

## HTTP-сервис

Перед запуском заполнить в `.env`:

```bash
B24_WEBHOOK_URL=https://example.bitrix24.ru/rest/USER_ID/WEBHOOK_TOKEN/
GENERATOR_API_TOKEN=<секретный-ключ>
GENERATOR_PUBLIC_URL=https://pdf.example.com
```

Секретный ключ можно сгенерировать командой:

```bash
python3 -c 'import secrets; print(secrets.token_urlsafe(32))'
```

Локальный запуск API:

```bash
python app.py
```

`app.py` автоматически читает `.env` из папки проекта.

Проверка:

```bash
curl http://127.0.0.1:8080/health
```

Получить готовый URL для поля `Handler` в Bitrix24:

```bash
python app.py --print-handler-url
```

или через запущенный сервис:

```bash
curl "https://pdf.example.com/handler-url?token=$GENERATOR_API_TOKEN"
```

В ответе будет `handlerUrl` вида:

```text
https://pdf.example.com/generate?token=<секретный-ключ>&itemId={{ID}}
```

Именно эту строку нужно вставить в `Handler` исходящего webhook/робота Bitrix24.
Тип PDF по умолчанию берется из поля `Тип документа` в карточке смарт-процесса.

Генерация PDF и добавление в таймлайн:

```bash
curl -X POST http://127.0.0.1:8080/generate \
  -H "Authorization: Bearer $GENERATOR_API_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"itemId": 2}'
```

Можно явно указать тип документа:

```bash
curl -X POST http://127.0.0.1:8080/generate \
  -H "Authorization: Bearer $GENERATOR_API_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"itemId": 2, "docType": "Declaración penales"}'
```

Ответ:

```json
{
  "ok": true,
  "itemId": 2,
  "entityTypeId": 1038,
  "documentType": "RETA",
  "timelineCommentId": 123,
  "output": "generated/item_2_20260618_140000.pdf"
}
```

Для Bitrix-робота нужен публичный HTTPS-адрес клиентского сервера, который проксирует запрос на `/generate`.
Если нужно зафиксировать конкретный тип документа прямо в handler URL, добавьте `docType`:

```text
https://pdf.example.com/generate?token=<секретный-ключ>&itemId={{ID}}&docType=RETA
```

Параметр с секретом можно назвать `token`, `key`, `secret`, `secretKey` или `generatorToken`; рекомендуемый вариант — `token`.
Сервис скрывает эти параметры в своих access-log строках.

## Демо через временный туннель

Для локальной демонстрации можно поднять API и пробросить его наружу:

```bash
set -a
. .env
set +a
python app.py
```

В другом терминале:

```bash
npx --yes localtunnel --port 8080
```

`localtunnel` выдаст временный HTTPS URL вида:

```text
https://example.loca.lt
```

Для Bitrix-робота использовать:

```text
POST https://example.loca.lt/generate
Authorization: Bearer <GENERATOR_API_TOKEN>
Content-Type: application/json
```

Тело запроса:

```json
{
  "itemId": "{{ID}}"
}
```

Туннель временный: URL меняется после перезапуска и подходит только для демонстрации.

Если в роботе Bitrix24 есть только поле `Handler` и нельзя настроить headers/body, используйте URL с параметрами:

```text
https://example.loca.lt/generate?token=<GENERATOR_API_TOKEN>&itemId={{ID}}
```

Это универсальный вариант: тип PDF берется из поля `Тип документа` в карточке смарт-процесса.

Для явного типа документа:

```text
https://example.loca.lt/generate?token=<GENERATOR_API_TOKEN>&itemId={{ID}}&docType=RETA
```

Вместо `{{ID}}` нужно подставить переменную ID элемента смарт-процесса.
Если Bitrix подставляет значение вида `T40e_2`, это нормально: сервис извлечет из него ID элемента `2`.
