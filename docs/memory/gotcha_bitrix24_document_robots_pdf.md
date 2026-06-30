# Bitrix24 Document Robot And PDF Gotchas

Confirmed on 2026-06-18 in portal `elrelocator.bitrix24.ru`.

Bitrix24 outgoing webhook robots in CRM smart processes may send the item id in a prefixed form like `T40e_2`, not just `2`. A generator endpoint should parse the trailing numeric id.

Some Bitrix24 robot configurations expose only a `Handler` field and do not allow custom headers/body. For these, put auth and parameters into the URL query string, for example `token`, `itemId`, optional `docType`, and optional `attachTimeline`.

Bitrix24 timeline preview can show filled AcroForm PDFs as empty if widget appearances are not flattened. Bake/flatten widgets after filling PDF fields before attaching to the timeline.

For dynamic CRM stage setup, Bitrix24 rejects adding an intermediate stage after a successful stage with the message "Нельзя создать промежуточную стадию после успешной". Move/renumber final success/failure stages farther down first, then add the intermediate stage, then normalize sorting.
