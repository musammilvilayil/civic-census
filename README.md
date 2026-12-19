# AI-Assisted Civic Intelligence Platform

## Run cheyyaan
**`setup.bat` double-click cheyyuka.** Athu computer check cheyyum: Python, Visual C++ runtime, packages, website, AI models. Illaathathu install cheyyum (Windows chodichaal **Y / Yes** kodukkuka), server run aakkum, link kaanikkum (sadharana http://localhost:8000) browser-il thurakkum. Nirthaan `Ctrl+C`.

Aadyathe thavana internet venam, 10-20 minute edukkaam. Pinne ella thavanayum ithe file; vegam thurakkum. Onnum maattaathe check mathram: `setup.bat -CheckOnly`. Windows 10/11 (64-bit) mathram.

Moonnu tharam users: **Normal user** (sign in venda, nere report cheyyaam), **Authority**, **Admin**. Staff sign in page-il Authority-kkum Admin-num demo buttons undu; password venda.

## Demo kaanikkenda vidham (5 minute)
1. **Normal user** (sign in illaathe) → Report an issue → Pothole → photo ([test-images](test-images/README.md)-il 9 category, 5 photo veetham undu; AI box kaanam) → location Paripally aduthu → send. Tracking ID kittum, 10 km-nullile ettavum aduthulla authority-kku thaane pokum.
2. Athe sthalathu veendum report cheythaal **duplicate** aayi merge aakum, priority koodum.
3. Staff sign in → **Authority** → Dashboard → "Needs you"-ile complaint → Start work → after photo → Mark resolved. ("I am busy" ennathu 10 km-nullile aduthha authority-kku maattum.)
4. Sign out → **My reports** → rating → complaint Closed.
5. **Admin** → Dashboard → oru complaint → "Demo: miss the deadline now" → **escalation** + reassign.
6. **Statistics** page-il ennangal, samayam, rating; Dashboard-il **Map** button map kaanikkum.
7. Footer → **Join as an authority** → location koduthu request ayakkuka → Admin → People → map-il area nokki Approve cheyyuka.

Authority demo button Paripally Authority aanu; Chathannoor, Kollam Town authority-kalum undu.

## Enthokke undu
| Report-ile / diagram-ile feature | Engane |
|---|---|
| Image detection, confidence | CLIP + train cheytha head prashnam enthanennu parayum, YOLOE-26 sthalam (box) kandupidikkum (allenkil ningalude `models/civic.pt`) |
| Severity, priority | Severity 40% + location 25% + report count 20% + confidence 15%; open manhole, electric line ennivakku minimum High |
| Duplicate detection | 50 m + same category + image similarity (10 m-nullil aanenkil similarity venda) |
| Auto assign / routing | 10 km-nullile ettavum aduthulla authority. Aarum illenkil admin-nu ariyippu pokum; puthiya authority approve aayaal kaathirikkunnava avarkku pokum |
| Escalation | High 24 h, Medium 72 h, Low 7 days |
| Notification | App-il; email SMTP setting koduthaal |
| Users | Normal user (account illa; report cheytha browser orkkum, mattu device-il tracking ID), authority (location + admin approval, 10 km), admin |
| Tracking, before/after, rating | Undu |

**Illaathathu:** IVR voice call, SMS (paid service venam), native mobile app (website phone-il work aakum), online hosting.

## AI-ye kurichu satyam
- Training-il upayogikkaatha 123 real photos-il test cheythu: **96% sheri** (pazhaya model 55%). Pothole 21/24, garbage 13/14, open manhole 5/5, waterlogging 32/32, prashnam illaatha photo 47/48.
- Cheriya test aanu; open manhole 5 photo maathram. Keralathile photos vechu veendum test cheyyuka.
- Vellam niranja pothole chilappol waterlogging aayi kaanikkum. Box ellaa photo-yilum kittilla; chilappol cheriya bhaagam maathram kaanikkum.
- Water leakage, streetlight, road damage AI nokkilla; authority nokkum.
- AI-kku sure allenkil complaint "Under Review" aakum; authority allenkil admin category confirm cheyyum.
- Nalla accuracy-kku: [ml/TRAINING.md](ml/TRAINING.md).

## Settings (environment variables)
| Variable | Enthinu |
|---|---|
| `CIVIC_DEMO=0` | Demo buttons off. Aadyam `python run.py --create-admin` (backend folder-il, venv python vechu). Puthiya database-il thudanguka |
| `DATABASE_URL` | MySQL-lekku: `mysql+pymysql://user:password@localhost/civic` (MySQL-il test cheythittilla) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | Email notification (test cheythittilla) |

Data fresh aakkaan: server nirthi `backend/data/` folder delete cheyyuka. Pazhaya version-nte database undenkil athu `civic-old-...db` aayi maatti vechu puthiyathu thudangum.

10 km maattaan: `backend/app/config.py`-il `AUTHORITY_RADIUS_KM`.

## Internet venda sthalangal
Aadyathe setup, map tiles (OpenStreetMap). Bakki ellaam local aanu.

## Mattoru computer-il
GitHub-il ninnu **Code > Download ZIP**, extract cheyth `setup.bat` double-click cheyyuka. Venda programs athu thanne install cheyyum. `winget` illaatha pazhaya Windows-il download link kaanikkum. Disk-il kurach GB sthalam venam.

## Code
- `backend/app/` API, rules (`logic.py`), AI (`ai.py`)
- `backend/tests/` tests: `.venv\Scripts\python -m pytest`
- `frontend/src/` React website; maattiyaal `npm run build`
- `test-images/` upload cheythu nokkaan 45 photos, credits
- `ml/` training notebook
- Ultralytics YOLO AGPL-3.0 license aanu; commercial use-nu munpu nokkuka.
