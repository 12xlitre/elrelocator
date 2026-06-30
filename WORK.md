# WORK

## 2026-06-10 — Bitrix24 CRM deal fields

Status: completed.

Portal: `elrelocator.bitrix24.ru`

What changed:
- Standard deal field `Источник` (`SOURCE_ID`, CRM status entity `SOURCE`) was updated by appending missing source values.
- Existing source values were not deleted, renamed, or reordered.
- Existing `Звонок` source was reused and not duplicated.
- New deal user field `Список партнеров` was created.
- New field code: `UF_CRM_PARTNER_LIST`.
- New field type: enumeration, single value (`MULTIPLE=N`).
- New field was added to the shared deal details configuration for category `0` (`Общая`) in section `Контактные данные`, after `SOURCE_ID`.

Added source values:
- `TG_ads`
- `avito`
- `Сарафанка`
- `WA`
- `TG_Бот`
- `TG_Профиль`
- `Партнер`
- `Яндекс`
- `Гугл`
- `Instagram`
- `Facebook Ads (Meta)`
- `нейросеть`
- `Youtube`
- `Реферал`
- `Залив трафика Дмитрий`
- `вебинар`
- `заявка с сайта`
- `Яндекс Органик`
- `Гугл Органик`
- `Яндекс Директ`
- `Гугл Реклама`
- `ИИ (AI agents)`
- `Отзовики`
- `Гайды`
- `Рекомендации (клиенты)`
- `Рекомендации (партнёры)`
- `Чат`
- `Телеграм-канал`

Partner list values, in final order:
- `Tabby`
- `DreamLife Spain`
- `Антон (Уфа)`
- `Immigration Relocator (Португалия)`
- `ReloHelper Дима Амиго`
- `Move luck`
- `Global relocate`
- `Наталья`
- `Алексей Чесноков`
- `AnytimeAnywhere`
- `Катрин`
- `Ксения`
- `Сербиновы`
- `Дмитрий и Екатерина`
- `Александр`
- `Ирина Jagala Costa`
- `Migronis (Гульнара)`
- `Михаил`
- `Николай Цагалов`
- `Вадим`
- `BTC Sarria Кирилл Федотов`
- `Захар`
- `Континенталь (Крипто Хантер, Никита Панов)`
- `World Open`
- `Евгений`
- `Другое`

Verification:
- REST profile confirmed webhook user had admin rights.
- `crm.status.list` confirmed new source values in `SOURCE`.
- `crm.deal.userfield.get` confirmed `UF_CRM_PARTNER_LIST` values and ordering.
- `crm.deal.details.configuration.get` confirmed `UF_CRM_PARTNER_LIST` appears after `SOURCE_ID` in the `Контактные данные` section for category `0`.

Notes:
- The webhook URL/token was intentionally not stored here.
- Bitrix reset the first enumeration item's sort from `0`; the list was corrected with explicit sorts starting at `100`.

Next:
- User may visually confirm the field appears in the deal card UI.

## 2026-06-18 — Bitrix24 smart process for document templates

Status: demo-ready; production deployment pending.

Portal: `elrelocator.bitrix24.ru`

What changed:
- New CRM smart process was created: `Документы / Заявления`.
- Smart process id: `8`.
- Smart process entityTypeId: `1038`.
- Smart process code: `DOCUMENT_APPLICATIONS`.
- Smart process was linked to deals through parent relation `entityTypeId=2`.
- Verification confirmed item field `parentId2` exists with title `Сделка`.
- Existing deals, deal fields, funnels, contacts, and portal settings were not changed.

Stages:
- Smart process stages were renamed without deleting existing statuses:
  - `DT1038_14:NEW` — `Черновик`.
  - `DT1038_14:PREPARATION` — `Заполняется`.
  - `DT1038_14:CLIENT` — `Готов к PDF`.
  - `DT1038_14:PDF_READY` — `PDF сформирован`.
  - `DT1038_14:PDF_ERROR` — `Ошибка`.
  - `DT1038_14:SUCCESS` — `Завершено`.
  - `DT1038_14:FAIL` — `Отменен`.
- 2026-06-18 correction: `PDF сформирован` was moved from the final success stage to a normal intermediate stage after `Готов к PDF`. Final `DT1038_14:SUCCESS` now remains separate as `Завершено`.
- 2026-06-18 correction: `Ошибка` was moved to a normal intermediate stage `DT1038_14:PDF_ERROR`; final failed stage `DT1038_14:FAIL` was renamed to `Отменен`.
- 2026-06-18 wrap correction: `DT1038_14:PREPARATION` (`Заполняется`) was restored and stage sorting was normalized.

Created smart process user fields:
- `UF_CRM_8_DOC_TYPE` — `Тип документа`, enumeration.
- `UF_CRM_8_SIGN_DATE` — `Дата подписания`, date.
- `UF_CRM_8_APPL_NAME` — `Имя заявителя`, string.
- `UF_CRM_8_APPL_LAST1` — `Первая фамилия заявителя`, string.
- `UF_CRM_8_APPL_LAST2` — `Вторая фамилия заявителя`, string.
- `UF_CRM_8_GENDER` — `Пол`, enumeration.
- `UF_CRM_8_MARITAL` — `Семейное положение`, enumeration.
- `UF_CRM_8_BIRTHDATE` — `Дата рождения`, date.
- `UF_CRM_8_BIRTH_PLACE` — `Место рождения / Localidad`, string.
- `UF_CRM_8_BIRTH_COUNTRY` — `Страна рождения`, string.
- `UF_CRM_8_NATIONALITY` — `Гражданство / Nacionalidad`, string.
- `UF_CRM_8_PASSPORT` — `Паспорт`, string.
- `UF_CRM_8_NIE` — `NIE`, string.
- `UF_CRM_8_FATHER_NAME` — `Имя отца`, string.
- `UF_CRM_8_MOTHER_NAME` — `Имя матери`, string.
- `UF_CRM_8_PHONE` — `Телефон`, string.
- `UF_CRM_8_EMAIL` — `Email`, string.
- `UF_CRM_8_ES_ADDRESS` — `Адрес в Испании`, string.
- `UF_CRM_8_ES_HOUSE` — `Номер дома`, string.
- `UF_CRM_8_ES_PISO` — `Этаж / Piso`, string.
- `UF_CRM_8_ES_CITY` — `Город / Localidad`, string.
- `UF_CRM_8_ES_CP` — `Индекс / CP`, string.
- `UF_CRM_8_ES_PROVINCE` — `Провинция`, string.

Second-layer user fields created:
- Representative fields: `UF_CRM_8_REP_NAME`, `UF_CRM_8_REP_DOC`, `UF_CRM_8_REP_ADDRESS`, `UF_CRM_8_REP_HOUSE`, `UF_CRM_8_REP_PISO`, `UF_CRM_8_REP_CITY`, `UF_CRM_8_REP_CP`, `UF_CRM_8_REP_PROV`, `UF_CRM_8_REP_PHONE`, `UF_CRM_8_REP_EMAIL`, `UF_CRM_8_REP_LEGAL`, `UF_CRM_8_REP_LEGAL_DOC`, `UF_CRM_8_REP_CARGO`, `UF_CRM_8_DEHU_CONSENT`.
- Company fields: `UF_CRM_8_COMP_NAME`, `UF_CRM_8_COMP_NIF`, `UF_CRM_8_COMP_ACTIVITY`, `UF_CRM_8_COMP_OCCUP`, `UF_CRM_8_COMP_ADDRESS`, `UF_CRM_8_COMP_HOUSE`, `UF_CRM_8_COMP_PISO`, `UF_CRM_8_COMP_CITY`, `UF_CRM_8_COMP_CP`, `UF_CRM_8_COMP_PROV`, `UF_CRM_8_COMP_PHONE`, `UF_CRM_8_COMP_EMAIL`, `UF_CRM_8_COMP_REP`, `UF_CRM_8_COMP_REP_DOC`, `UF_CRM_8_COMP_REP_CARGO`, `UF_CRM_8_COMP_DISP`.
- Family/MI-F fields: `UF_CRM_8_FAM_REL`, `UF_CRM_8_MAIN_REGNUM`, `UF_CRM_8_MAIN_PASS`, `UF_CRM_8_MAIN_NIE`, `UF_CRM_8_MAIN_NAME`, `UF_CRM_8_MAIN_LAST`.
- Fee/entry fields: `UF_CRM_8_NRC`, `UF_CRM_8_ENTRY_DATE`, `UF_CRM_8_ENTRY_FROM`, `UF_CRM_8_STAY_REASON`, `UF_CRM_8_STAY_TIME`.

Card layout:
- Common card layout (`scope=C`) was configured for smart process `entityTypeId=1038`, category `14`.
- Section `Основное`: `title`, `parentId2`, `contactIds`, `companyId`, `assignedById`.
- Section `Документ`: `UF_CRM_8_DOC_TYPE`, `UF_CRM_8_SIGN_DATE`.
- Section `Заявитель`: applicant identity, passport/NIE, parents, phone, email.
- Section `Адрес в Испании`: Spain address fields.
- 2026-06-18 correction: card layout field names were rewritten from camelCase API keys to original field names (`TITLE`, `PARENT_ID_2`, `UF_CRM_8_*`) because Bitrix UI showed empty sections with camelCase names.
- Common card layout was forced for all users for this new smart process only via `crm.item.details.configuration.forceCommonScopeForAll`.
- 2026-06-18 second-layer layout: added sections `Представитель`, `Компания / entidad`, `Семья / MI-F`, `Въезд в Испанию`; moved `UF_CRM_8_NRC` into `Документ`.

Test item:
- Test deal: `622`.
- Test smart process item was created: id `2`.
- Test item title: `DEMO: документы по сделке 622`.
- Verification confirmed `parentId2=622` and `crm.item.list` by `filter[parentId2]=622` returned this item.
- 2026-06-18 demo data update: smart item `2` was filled with realistic demo values across applicant, Spain address, representative, company, family/MI-F, fee, and Spain entry fields.
- Smart item `2` is currently on stage `DT1038_14:CLIENT` (`Готов к PDF`) and its generated-PDF timeline comments are cleared.

PDF generation:
- Added local generator script: `scripts/generate_reta.py`.
- Script reads smart process item `entityTypeId=1038` from Bitrix24 through `B24_WEBHOOK_URL`.
- Script maps normalized smart fields to `templates/RETA.pdf` AcroForm fields.
- Test output generated: `generated/reta_item_2.pdf`.
- Verification with PyMuPDF confirmed output form fields contain test values: `DEX_NOMBRE=TEST`, `DEX_APE1=CLIENT`, `TIT PASS=TEST123`, sign date `18/06/2026`.
- 2026-06-18 correction: initial pypdf output stored values but did not reliably render visible field appearances in PDF viewers. `scripts/generate_reta.py` now writes visible widget appearances with PyMuPDF, and `generated/reta_item_2.pdf` was regenerated. Preview `generated/reta_item_2.png` visually shows the filled values.
- 2026-06-18 Bitrix preview correction: Bitrix timeline preview may show AcroForm widget PDFs as empty. `scripts/generate_document.py` now calls `doc.bake(widgets=True)` after filling fields, producing flattened PDFs with no form widgets. Verified fresh RETA output `item_2_20260618_111215_414107.pdf`: contains demo text and has `widgets=0`.
- 2026-06-18 portability update: added `README.md`, `requirements.txt`, `.env.example`, `.gitignore`, and `generated/.gitkeep` so the generator can be moved to a client-owned server more easily.
- `scripts/generate_reta.py` now reads `B24_DOCUMENT_ENTITY_TYPE_ID` from environment, defaulting to `1038`.
- Real webhook secrets must stay outside repo files; use `.env` based on `.env.example`.
- 2026-06-18 timeline upload: `scripts/generate_reta.py` supports `--attach-timeline`, which adds the generated PDF to the smart item timeline via `crm.timeline.comment.add`.
- Test timeline comment was created for smart item `2`: comment id `8292`, attached file `reta_item_2_timeline.pdf` with Bitrix disk file id `5372`.
- 2026-06-18 universal generator: added `scripts/generate_document.py`; `scripts/generate_reta.py` is now a compatibility wrapper.
- Implemented document types in universal generator: `MI-T`, `MI-F`, `MI-TIE`, `RETA`, `Declaración penales`, `Declaración entrada`, `Designación representante`.
- Universal generator can read document type from `UF_CRM_8_DOC_TYPE` or accept explicit `--doc-type`.
- Test `Declaración penales` generated for smart item `2` and attached to timeline: comment id `8294`, file `declaracion_penales_item_2.pdf`, Bitrix disk file id `5374`.
- Test `Declaración entrada` generated for smart item `2` and attached to timeline: comment id `8346`, file `item_2_20260618_111831_235565.pdf`, Bitrix disk file id `5412`; verified filled values and `widgets=0`.
- Test `Designación representante` generated for smart item `2` and attached to timeline using overlay text because the PDF has no AcroForm fields. Final demo file: comment id `8350`, file `item_2_20260618_112340_209666.pdf`, Bitrix disk file id `5416`; verified applicant, representative, and address values.
- 2026-06-18 `Designación representante` visual correction: adjusted applicant/representative address rows, `Nº`, `Piso`, lower `Localidad / C.P. / Provincia`, and moved the bottom date one line above the dotted date line. Latest corrected timeline file: comment id `8354`, file `designacion_representante_item_2_fixed.pdf`.
- 2026-06-18 second `Designación representante` visual correction: lowered the upper `Localidad / C.P. / Provincia` row and `Teléfono / E-mail` row, added tight white backing so dotted lines do not cross values, and aligned lower `Domicilio en España / Nº / Piso`. Latest corrected timeline file: comment id `8356`, file `designacion_representante_item_2_fixed_2.pdf`.
- 2026-06-18 implemented remaining templates:
  - `MI-F`: timeline comment id `8372`, file `mi_f_item_2_demo.pdf`.
  - `MI-T`: timeline comment id `8374`, file `mi_t_item_2_demo.pdf`.
  - `MI-TIE`: timeline comment id `8376`, file `mi_tie_item_2_demo.pdf`.
- `MI-T`, `MI-F`, and `MI-TIE` use AcroForm fields and are flattened after filling. Verification confirmed `widgets=0` and visible applicant/company/representative fields in generated PDFs.
- AcroForm filling now supports text fields, checkboxes, and radio buttons, plus dynamic font sizing for long values in narrow fields.
- 2026-06-18 timeline cleanup: generated PDF comments were deleted from test smart item `2`; final `crm.timeline.comment.list` returned `total=0`.
- 2026-06-18 stage automation update: after `add_timeline_comment` succeeds, `scripts/generate_document.py` updates the smart item stage to `B24_DOCUMENT_PDF_READY_STAGE_ID` (default `DT1038_14:PDF_READY`, `PDF сформирован`). The legacy env `B24_DOCUMENT_SUCCESS_STAGE_ID` is still accepted as fallback.
- On generation errors with `attach_timeline=true`, `scripts/generate_document.py` updates the smart item stage to `B24_DOCUMENT_PDF_ERROR_STAGE_ID` (default `DT1038_14:PDF_ERROR`, `Ошибка`). The legacy env `B24_DOCUMENT_FAILURE_STAGE_ID` is accepted as fallback.
- Verification: simulated a missing-template error for `MI-F`; item `2` moved to `DT1038_14:PDF_ERROR` and no timeline comment was created.
- Verification: generated a successful `MI-F`; item `2` moved to `DT1038_14:PDF_READY`, then test timeline comment `8408` was deleted and item `2` was returned to `DT1038_14:CLIENT`; final timeline comment count is `0`.
- Verification: generated a test `MI-F`, confirmed item `2` moved to `DT1038_14:PDF_READY`, deleted test timeline comment `8398`, then returned item `2` to `DT1038_14:CLIENT`; final timeline comment count is `0`.

HTTP service:
- Added `app.py` with `GET /health` and `POST /generate`.
- `POST /generate` requires `GENERATOR_API_TOKEN` through `Authorization: Bearer ...` or `X-Generator-Token`.
- `POST /generate` request body: `{"itemId": 2, "docType": "RETA", "attachTimeline": true}`; `docType` is optional, `attachTimeline` defaults to `true`.
- Service uses `B24_WEBHOOK_URL`, `B24_DOCUMENT_ENTITY_TYPE_ID`, `B24_DOCUMENT_PDF_READY_STAGE_ID`, `B24_DOCUMENT_PDF_ERROR_STAGE_ID`, `GENERATOR_HOST`, `GENERATOR_PORT`, `GENERATOR_OUTPUT_DIR`, `GENERATOR_LOG_LEVEL` from environment.
- Added HTTP service settings to `.env.example` and usage docs to `README.md`.
- Verification: local service on port `8091` generated `Declaración penales` and attached it to smart item `2`; timeline comment id `8300`, Bitrix disk file id `5378`.
- Verification: local service on port `8092` generated RETA with `attachTimeline=false`; response returned `timelineCommentId=null`.
- Integration hardening: Bitrix REST calls now have explicit timeouts and limited retry/backoff on network errors, HTTP `429`, and HTTP `5xx`.
- 2026-06-30 deployment-handler update: `app.py` now reads `.env` automatically, supports `GENERATOR_PUBLIC_URL`, exposes protected `GET /handler-url`, and can print the ready Bitrix handler URL with `python app.py --print-handler-url`.
- Handler URLs use `token=<GENERATOR_API_TOKEN>&itemId={{ID}}`; `key`, `secret`, `secretKey`, and `generatorToken` are accepted aliases. Secret query params are redacted from service access logs.

Temporary tunnel demo:
- Local API was started on `127.0.0.1:8093`.
- `localtunnel` public URL: `https://nice-pens-begin.loca.lt`.
- External `/health` check succeeded.
- External `/generate` without token returned `401`.
- External `/generate` with demo token created RETA for smart item `2`; timeline comment id `8302`, Bitrix disk file id `5384`.
- Demo token was used only for this temporary run and is not stored here.
- After demo data fill, external `/generate` created fresh files:
  - RETA: timeline comment id `8310`, Bitrix disk file id `5392`, file `item_2_20260618_110428_316131.pdf`.
  - `Declaración penales`: timeline comment id `8312`, Bitrix disk file id `5394`, file `item_2_20260618_110429_834554.pdf`.
- 2026-06-18 handler-only support: `app.py` now accepts `token`, `itemId`, `docType`, and `attachTimeline` as query parameters, for Bitrix robots that only provide a `Handler` URL field.
- Verified handler-only tunnel URL with `POST /generate?token=...&itemId=2&docType=RETA`: timeline comment id `8316`.
- 2026-06-18 robot debug: Bitrix outgoing webhook robot sent `itemId=T40e_2`; `app.py` now parses prefixed ids like `T40e_2` into item id `2` and handles form-urlencoded POST bodies from Bitrix robots. Verified with tunnel URL: timeline comment id `8320`, Bitrix disk file id `5400`.
- 2026-06-18 flattened timeline file: after restarting service with flattened PDF generation, tunnel URL created RETA timeline comment id `8328`, Bitrix disk file id `5404`, file `item_2_20260618_111215_414107.pdf`.
- 2026-06-18 all 7 document types are available in `/health`: `Declaración entrada`, `Declaración penales`, `Designación representante`, `MI-F`, `MI-T`, `MI-TIE`, `RETA`.
- Universal handler mode was verified through the tunnel with no explicit `docType` and `attachTimeline=false`; service resolved the document type from smart item field `UF_CRM_8_DOC_TYPE`.
- Current webhook method list exposes `crm.automation.trigger.*`, but no REST method for editing the existing outgoing webhook robot was visible. The robot handler should be set in Bitrix24 UI to the universal URL.
- Demo processes were stopped on 2026-06-18 after file checks:
  - local API on `127.0.0.1:8093` stopped;
  - public localtunnel URL `https://nice-pens-begin.loca.lt` stopped.
- The stopped temporary handler used this shape:
  `https://nice-pens-begin.loca.lt/generate?token=<demo-token>&itemId={{ID}}`
- For the Bitrix24 outgoing webhook robot on stage `Готов к PDF`, use the same universal handler shape, but with the active production/tunnel HTTPS host:
  `https://<active-host>/generate?token=<token>&itemId={{ID}}`

Next:
- User action before the next temporary demo: start the API/tunnel again and update the Bitrix24 robot handler to the active universal URL, without `docType`.
- Deploy `app.py` behind HTTPS on the future client server.
- Replace `localtunnel` and the demo token with a permanent HTTPS endpoint and a production secret.
- Optional product polish: add an error comment with a short diagnostic text when generation fails.
