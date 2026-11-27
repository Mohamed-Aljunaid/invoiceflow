# Evaluation report: agent

Model: `gemini/gemini-3.5-flash-lite`, agent (max 2 retries). Date: 2026-11-27.

# Scores

## sroie: 50 files, 0 extraction errors

| Field | Precision | Recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| supplier.name | 0.880 | 0.880 | 0.880 | 44 | 6 | 6 |
| supplier.address | 0.720 | 0.720 | 0.720 | 36 | 14 | 14 |
| invoice_date | 1.000 | 1.000 | 1.000 | 50 | 0 | 0 |
| total | 1.000 | 1.000 | 1.000 | 50 | 0 | 0 |
| **overall** | 0.900 | 0.900 | 0.900 | 180 | 20 | 20 |

### Agent

| Files | Approved | Needs review | Review rate | Requests | Approved but wrong | Wrong files sent to review |
|---|---|---|---|---|---|---|
| 50 | 46 | 4 | 8% | 59 | 15 | 3 of 18 |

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

### Agent

| Files | Approved | Needs review | Review rate | Requests | Approved but wrong | Wrong files sent to review |
|---|---|---|---|---|---|---|
| 20 | 20 | 0 | 0% | 20 | 0 | 0 of 0 |

# Errors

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

#### supplier.address (14)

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
| X51006557119.jpg | Lot 3, Jalan Pelabur 23/1, 40300 Shah Alam, Selangor | LOT 3, JALAN PELABUR 23/1, 40300 SHAH ALAM, SELANGOR. |
| X51008114284.jpg | LOT 1851-A & 1851-B, JALAN KPB 6, KAWASAN PERINDUSTRIAN BALAKONG, 43300 SERI KEMBANGAN, SELANGOR | LOT 1851-A & 1851-B, JALAN KPB 6, KAWASAN PERINDUSTRIAN BALAKONG, KAWASAN PERINDUSTRIAN BALAKONG, 43300 SERI KEMBANGAN, SELANGOR |


## own

No field errors.
