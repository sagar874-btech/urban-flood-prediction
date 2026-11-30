# Government ward corrigenda cross-check (27 November 2026)

Three Karnataka Gazette corrigenda dated 1 December 2025 explain the set of eight material differences found in the prior comparison between the December-version GeoJSON and the earlier reference KML. The sources were retrieved as parsed PDF text from the OpenCity public mirror; attempts to retrieve page screenshots failed (cache miss). The text is a governmental notification, not independently surveyed coordinates. Retain both source datasets and keep the present December-version research geometries unchanged until an authoritative spatial file is obtained.

| Corporation | Existing/reference discrepancies | Government notification evidence | Decision |
|---|---|---|---|
| North | IDs 1 and 3 exchanged geometries (best cross-ID IoU 1.0) | UDD 292 BBS 2025, 1 Dec, Annexure II p.5: old 1 becomes 3 (Chowdeshwari); old 3 becomes 1 (Raja Kempegowda). | Existing North 1 Raja Kempegowda assignment for the Yelahanka centroid agrees with the revised numbering and name. Reference KML retains earlier naming/numbering. Do not swap current IDs. |
| Central | IDs 15 and 16 | UDD 289 BBS 2025, 1 Dec, Annexure II p.5: revised descriptions for Indiranagar and New Thippasandra boundaries. | The differing wards coincide with amended wards. Exact polygon compliance not certified. |
| South | IDs 56, 60, 65, 66 | UDD 293 BBS 2025, 1 Dec, Annexure II Part B: revised boundary descriptions in these wards. | Discrepancy set coincides with amendments; exact geometry compliance not certified. |

References (official documents mirrored by OpenCity):
- North: https://data.opencity.in/dataset/863209cb-4ced-4f51-b5c5-156939c50922/resource/23f4e8ed-a929-408b-9a8d-cb224e842cf9/download/9480.pdf
- Central: https://data.opencity.in/dataset/863209cb-4ced-4f51-b5c5-156939c50922/resource/775deee6-b5bc-448a-9eb7-e990ac009a04/download/9478.pdf
- South: https://data.opencity.in/dataset/863209cb-4ced-4f51-b5c5-156939c50922/resource/90602667-d8c7-4e7f-9990-fb2537eb0215/download/9481.pdf

The December amendment explains the discrepancy but does not prove that every digitized boundary follows the legal description. Independent positional and ground-reference validation remains open. No geometries, derived joins or model metrics were changed in this revision.
