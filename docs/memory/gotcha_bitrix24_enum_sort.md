# Bitrix24 REST Enumeration Sorting

Confirmed on 2026-06-10 in portal `elrelocator.bitrix24.ru`.

When creating a CRM user field of type `enumeration`, Bitrix24 may rewrite an enum item with `SORT=0` to `SORT=500`, which can move the first value down in the list.

Use explicit positive sort values from the start, for example `100`, `200`, `300`, and verify with `crm.deal.userfield.get` after creation. If order is wrong, update the field with `crm.deal.userfield.update` and preserve enum item `ID` values.
