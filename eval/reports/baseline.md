# Evaluation report: baseline

Model: `gemini/gemini-3.5-flash-lite`, single extraction call. Date: 2026-11-26.

# Scores

## fatura: 100 files, 0 extraction errors

| Field | Precision | Recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| supplier.name | 0.971 | 0.971 | 0.971 | 66 | 2 | 2 |
| supplier.address | 0.939 | 0.939 | 0.939 | 77 | 5 | 5 |
| buyer.name | 0.871 | 0.974 | 0.919 | 74 | 11 | 2 |
| buyer.address | 0.835 | 0.934 | 0.882 | 71 | 14 | 5 |
| invoice_number | 0.957 | 1.000 | 0.978 | 88 | 4 | 0 |
| invoice_date | 1.000 | 1.000 | 1.000 | 98 | 0 | 0 |
| due_date | 1.000 | 1.000 | 1.000 | 58 | 0 | 0 |
| currency | 0.717 | 1.000 | 0.835 | 66 | 26 | 0 |
| subtotal | 1.000 | 1.000 | 1.000 | 68 | 0 | 0 |
| discount | 1.000 | 1.000 | 1.000 | 24 | 0 | 0 |
| tax | 0.957 | 1.000 | 0.978 | 44 | 2 | 0 |
| total | 0.988 | 1.000 | 0.994 | 84 | 1 | 0 |
| **overall** | 0.926 | 0.983 | 0.954 | 818 | 65 | 14 |

## sroie: 50 files, 0 extraction errors

| Field | Precision | Recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| supplier.name | 0.880 | 0.880 | 0.880 | 44 | 6 | 6 |
| supplier.address | 0.740 | 0.740 | 0.740 | 37 | 13 | 13 |
| invoice_date | 1.000 | 1.000 | 1.000 | 50 | 0 | 0 |
| total | 1.000 | 1.000 | 1.000 | 50 | 0 | 0 |
| **overall** | 0.905 | 0.905 | 0.905 | 181 | 19 | 19 |

## own: 20 files, 0 extraction errors

| Field | Precision | Recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| supplier.name | 1.000 | 1.000 | 1.000 | 20 | 0 | 0 |
| supplier.address | 1.000 | 1.000 | 1.000 | 20 | 0 | 0 |
| buyer.name | 1.000 | 1.000 | 1.000 | 20 | 0 | 0 |
| buyer.address | 1.000 | 1.000 | 1.000 | 16 | 0 | 0 |
| invoice_number | 1.000 | 1.000 | 1.000 | 20 | 0 | 0 |
| invoice_date | 1.000 | 1.000 | 1.000 | 20 | 0 | 0 |
| due_date | 1.000 | 1.000 | 1.000 | 14 | 0 | 0 |
| currency | 1.000 | 1.000 | 1.000 | 16 | 0 | 0 |
| subtotal | 1.000 | 1.000 | 1.000 | 14 | 0 | 0 |
| discount | 1.000 | 1.000 | 1.000 | 3 | 0 | 0 |
| tax | 1.000 | 1.000 | 1.000 | 14 | 0 | 0 |
| total | 1.000 | 1.000 | 1.000 | 20 | 0 | 0 |
| **overall** | 1.000 | 1.000 | 1.000 | 197 | 0 | 0 |

### Line items

| Field | Precision | Recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| line_items.description | 1.000 | 1.000 | 1.000 | 120 | 0 | 0 |
| line_items.quantity | 1.000 | 1.000 | 1.000 | 120 | 0 | 0 |
| line_items.unit_price | 1.000 | 1.000 | 1.000 | 120 | 0 | 0 |
| line_items.line_total | 1.000 | 1.000 | 1.000 | 120 | 0 | 0 |
| **overall** | 1.000 | 1.000 | 1.000 | 480 | 0 | 0 |
| row exact | 1.000 | 1.000 | 1.000 | 120 | 0 | 0 |

# Errors

## fatura

### Files with the most errors

| File | Wrong fields |
|---|---|
| Template18_Instance182.jpg | 5 |
| Template18_Instance183.jpg | 4 |
| Template1_Instance188.jpg | 3 |
| Template22_Instance199.jpg | 3 |
| Template34_Instance194.jpg | 3 |
| Template30_Instance194.jpg | 3 |
| Template34_Instance186.jpg | 3 |
| Template29_Instance193.jpg | 2 |
| Template30_Instance196.jpg | 2 |
| Template49_Instance179.jpg | 2 |

### Errors by field

#### supplier.name (2)

| File | Predicted | True |
|---|---|---|
| Template18_Instance182.jpg | SIMPDEHY | Montgomery, Harrison and Vaughan |
| Template18_Instance183.jpg | SIMPDEHY | Montgomery, Harrison and Vaughan |

#### supplier.address (5)

| File | Predicted | True |
|---|---|---|
| Template1_Instance188.jpg | 16424 Timothy Mission Markville, AK 5894 US | 16424 Timothy Mission, Markville, AK 58294 US |
| Template8_Instance188.jpg | 8110 Lee Haven, West Michele, IN 2379 US | 8110 Lee Haven, West Michele, IN 23979 US |
| Template18_Instance182.jpg | Montgomery, Harrison and Vaughan, Address:840 Anderson Locks Mariatown, AL 01838 US | 840 Anderson Locks, Mariatown, AL 01838 US |
| Template34_Instance194.jpg | 6636 Hernandez Loaf Suite 714 Lisafurt, LA 33980 US | 66636 Hernandez Loaf Suite 714, Lisafurt, LA 33980 US |
| Template50_Instance194.jpg | 0344 Jonathan Club, Port Patricianshire, PW 72063 US | 0344 Jonathan Club, Port Patriciashire, PW 72063 US |

#### buyer.name (11)

| File | Predicted | True |
|---|---|---|
| Template18_Instance182.jpg | Sheryl Carrillo | None |
| Template22_Instance199.jpg | April Rice | None |
| Template30_Instance196.jpg | Steve Wilson | None |
| Template34_Instance194.jpg | Jamie Waters | None |
| Template49_Instance179.jpg | Rebecca Johnson | Daniel Lopez |
| Template18_Instance183.jpg | Steve Robinson | None |
| Template21_Instance196.jpg | Sierra Padilla | None |
| Template22_Instance194.jpg | John Cox | None |
| Template30_Instance194.jpg | Brian Green | None |
| Template34_Instance186.jpg | David Atkinson | None |
| Template49_Instance180.jpg | Mary Martinez | Kevin Rodriguez |

#### buyer.address (14)

| File | Predicted | True |
|---|---|---|
| Template18_Instance182.jpg | 022 Wood Drives Suite 951 Port Georgefort, NC 56237 US | None |
| Template22_Instance199.jpg | 10786 Ashley Landing Suite 379, New Robert, IN 48757 US | None |
| Template30_Instance196.jpg | 0232 Santiago Ridge Apt. 435 North Brettfurt, AS 05338 US | None |
| Template34_Instance194.jpg | 0578 Lang Harbor Troyborough, PW 53631 US | None |
| Template35_Instance185.jpg | 528 Mitchell Corners Suite 710, Bianchester, RI 22739 US | 528 Mitchell Corners Suite 710, Brianchester, RI 22739 US |
| Template49_Instance179.jpg | 94072 Ingram Rapid Suite 066 New Amymouth, RI 65376 US | 484 Craig Tunnel Suite 983, Bonnieside, CO 72887 US |
| Template18_Instance183.jpg | 950 Campbell Parks Lake Jillianburgh, WV 87764 US | None |
| Template21_Instance196.jpg | 17533 Nichole Passage Suite 063 Marcuschester, ME 05912 US | None |
| Template22_Instance194.jpg | 614 Vasquez Estate Suite 096, Coreybury, ID 52169 US | None |
| Template30_Instance194.jpg | 7286 Shawn Keys, Lydiaside, NJ 81248 US | None |
| Template34_Instance186.jpg | 269 Joshua Underpass Cookshire, AZ 23394 US | None |
| Template43_Instance198.jpg | 107 Davis Walks, Lake Marerettown, TN 05462 US | 107 Davis Walks, Lake Margarettown, TN 05462 US |
| Template45_Instance175.jpg | 7562 Bell Street, Myersborough, GA 52123 US | 77562 Bell Street, Myersborough, GA 52123 US |
| Template49_Instance180.jpg | 3593 Montgomery Fords Apt. 751, West Raymond, NV 88240 US | 2888 Rachel Ridge, Edwardberg, NM 16593 US |

#### invoice_number (4)

| File | Predicted | True |
|---|---|---|
| Template1_Instance188.jpg | 24 | None |
| Template37_Instance177.jpg | 81 | None |
| Template1_Instance194.jpg | 85 | None |
| Template37_Instance197.jpg | 44 | None |

#### currency (26)

| File | Predicted | True |
|---|---|---|
| Template1_Instance188.jpg | USD | None |
| Template3_Instance195.jpg | USD | None |
| Template6_Instance182.jpg | USD | None |
| Template11_Instance196.jpg | USD | None |
| Template13_Instance186.jpg | USD | None |
| Template14_Instance180.jpg | USD | None |
| Template16_Instance179.jpg | USD | None |
| Template17_Instance192.jpg | USD | None |
| Template18_Instance182.jpg | USD | None |
| Template22_Instance199.jpg | USD | None |
| Template26_Instance189.jpg | USD | None |
| Template29_Instance193.jpg | USD | None |
| Template36_Instance177.jpg | USD | None |
| Template44_Instance186.jpg | USD | None |
| Template45_Instance187.jpg | USD | None |
| Template47_Instance184.jpg | USD | None |
| Template2_Instance180.jpg | USD | None |
| Template15_Instance180.jpg | USD | None |
| Template17_Instance176.jpg | USD | None |
| Template18_Instance183.jpg | USD | None |
| Template24_Instance178.jpg | USD | None |
| Template25_Instance189.jpg | USD | None |
| Template26_Instance176.jpg | USD | None |
| Template33_Instance175.jpg | USD | None |
| Template34_Instance186.jpg | USD | None |
| Template47_Instance198.jpg | USD | None |

#### tax (2)

| File | Predicted | True |
|---|---|---|
| Template29_Instance193.jpg | 176.00 | None |
| Template29_Instance184.jpg | 77.97 | None |

#### total (1)

| File | Predicted | True |
|---|---|---|
| Template30_Instance194.jpg | 1061.19 | None |


## sroie

### Files with the most errors

| File | Wrong fields |
|---|---|
| X51005442378(1).jpg | 2 |
| X51005587267.jpg | 2 |
| X51005441407.jpg | 1 |
| X51005442327.jpg | 1 |
| X51005442333.jpg | 1 |
| X51005444037.jpg | 1 |
| X51005447833.jpg | 1 |
| X51005663277.jpg | 1 |
| X51005663324.jpg | 1 |
| X51005676541.jpg | 1 |

### Errors by field

#### supplier.name (6)

| File | Predicted | True |
|---|---|---|
| X51005441407.jpg | Geoventure Taste Of The World Sdn Bhd | TASTE OF THE WORLD SDN BHD |
| X51005442378(1).jpg | MYNEWS RETAIL SB | PAGOH REST AND SERVICE AREA |
| X51005587267.jpg | MYDIN | TRI SHAAS SDN BHD |
| X51005711451.jpg | RESTORAN WAN SHENG | RSTORAN WAN SHENG |
| X51005745214.jpg | 99 SPEED MART S/B (519537-X) | 99 SPEED MART S/B |
| X51006555814.jpg | GARDENIA BAKORIES (KL) SDN BHD | GARDENIA BAKERIES (KL) SDN BHD |

#### supplier.address (13)

| File | Predicted | True |
|---|---|---|
| X51005442327.jpg | 12, Jalan Tampoi 7/4, Kawasan Perindustrian Tampoi, 81200 Johor Bahru, Johor | 12, JALAN TAMPOI 7/4,KAWASAN PARINDUSTRIAN TAMPOI,81200 JOHOR BAHRU,JOHOR |
| X51005442333.jpg | 12, Jalan Tampoi 7/4, Kawasan Perindustrian Tampoi, 81200 Johor Bahru, Johor | 12, JALAN TAMPOI 7/4,KAWASAN PARINDUSTRIAN TAMPOI,81200 JOHOR BAHRU,JOHOR |
| X51005442378(1).jpg | PAGOH REST AND SERVICE AREA, LOT R1, KWS REHAT & RAWAT PAGOH ARAH UTARA, SIMPANG AMPAT PAGOH, LEBUHRAYA UTARA SELATAN,, 84600, PAGOH, JOHOR | LOT R1, KWS REHAT & RAWAT PAGOH ARAH UTARA, SIMPANG AMPAT PAGOH, LEBUHRAYA UTARA SELATAN, 84600,PAGOH,JOHOR |
| X51005444037.jpg | Nando's 1 Mont Kiara, Unit G-13, Ground Floor, No.1, Jln Kiara, Mont Kiara, 50480 Kuala Lumpur | UNIT G-13, GROUND FLOOR, NO.1 JLN KIARA, MONT KIARA 50480 KUALA LUMPUR |
| X51005447833.jpg | 176 JLN SUNGEI BESI, 57100 KUALA LUMPUR | 176 JLN SUNGEI BESI 57100 KUALA LUMPUR. |
| X51005587267.jpg | TRI SHAAS SDN BHD (728515-M) MYDIN MART SRI MUDA, 4-20, Jalan Ria 25/62 Taman Sri Muda Seksyen 25, 40400 Shah Alam Selangor | 4-20, JALAN RIA 25/62 TAMAN SRI MUDA SEKSYEN 25, 40400 SHAH ALAM SELANGOR |
| X51005663277.jpg | NO 290, JALAN AIR PANAS, SETAPAK, 53200, KUALA LUMPUR | NO 290, JALAN AIR PANAS. SETAPAK, 53200, KUALA LUMPUR. |
| X51005663324.jpg | NO 290, JALAN AIR PANAS, SETAPAK, 53200, KUALA LUMPUR | NO 290, JALAN AIR PANAS, SETAPAK, 53200, KUALA LUMPUR. |
| X51005676541.jpg | NO 290, JALAN AIR PANAS, SETAPAK, 53200, KUALA LUMPUR | NO 290, JALAN AIR PANAS, SETAPAK, 53200, KUALA LUMPUR. |
| X51005677328.jpg | NO 290, JALAN AIR PANAS, SETAPAK, 53200, KUALA LUMPUR | NO 290, JALAN AIR PANAS, SETAPAK, 53200, KUALA LUMPUR. |
| X51006329399(1).jpg | 69 JALAN NOVA US/N, SEKSYEN US SUBANG BE | 69 JALAN NOVA U5/N, SEKSYEN U5 SUBANG BE |
| X51006387932.jpg | NO 3, JALAN TAMAN JASA 2, SECTION U6, 40150 SHAH ALAM | NO 3, JALAN TAMAN JASA 2, SECTION U6, 40150 SHAH ALAM. |
| X51008114284.jpg | LOT 1851-A & 1851-B, JALAN KPB 6, KAWASAN PERINDUSTRIAN BALAKONG, 43300 SERI KEMBANGAN, SELANGOR | LOT 1851-A & 1851-B, JALAN KPB 6, KAWASAN PERINDUSTRIAN BALAKONG, KAWASAN PERINDUSTRIAN BALAKONG, 43300 SERI KEMBANGAN, SELANGOR |


## own

No field errors.
