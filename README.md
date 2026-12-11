# AI-Assisted Civic Intelligence Platform

## Run cheyyaan
`start.bat` double-click cheyyuka. Server ready aakumbol browser-il http://localhost:8000 thaane thurakkum. Nirthaan aa window-il `Ctrl+C`.

Sign in page-il demo buttons: **Citizen, Field worker, Authority, Admin**. Password venda.

## Demo kaanikkenda vidham (5 minute)
1. **Citizen** → Report an issue → Pothole → photo (AI box kaanam) → location → send. Tracking ID kittum, worker thaane assign aakum.
2. Athe sthalathu veendum report cheythaal **duplicate** aayi merge aakum, priority koodum.
3. **Field worker** → My tasks → Start work → after photo → Mark resolved. ("I am busy" ennathu mattoru worker-kku maattum.)
4. **Citizen** → rating → complaint Closed.
5. **Admin** → Dashboard (map, stats) → oru complaint → "Demo: miss the deadline now" → **escalation** + reassign.
6. People page-il puthiya staff account approve cheyyuka.

Road Maintenance-nte demo worker/authority aanu buttons-il. Athukondu worker screen kaanaan Pothole report cheyyuka, location Paripally aduthu.

## Enthokke undu
| Report-ile / diagram-ile feature | Engane |
|---|---|
| Image detection, confidence | YOLOE-26 (allenkil ningalude `models/civic.pt`) |
| Severity, priority | Severity 40% + location 25% + report count 20% + confidence 15%; open manhole, electric line ennivakku minimum High |
| Duplicate detection | 50 m + same category + image similarity (10 m-nullil aanenkil similarity venda) |
| Auto assign / routing | Department → zone → ettavum kuravu task ulla worker |
| Escalation | High 24 h, Medium 72 h, Low 7 days |
| Notification | App-il; email SMTP setting koduthaal |
| Roles | Citizen, worker, authority, admin; staff-nu admin approval |
| Tracking, before/after, rating | Undu |

**Illaathathu:** IVR voice call, SMS (paid service venam), native mobile app (website phone-il work aakum), online hosting.

## AI-ye kurichu satyam
- Training cheyyaatha model aanu ippo. Oru pothole photo-yil test cheythu (65–68% confidence). Garbage, manhole, waterlogging photos-il **test cheythittilla**.
- AI-kku sure allenkil complaint "Under Review" aakum; officer category confirm cheyyum.
- Nalla accuracy-kku: [ml/TRAINING.md](ml/TRAINING.md).

## Settings (environment variables)
| Variable | Enthinu |
|---|---|
| `CIVIC_DEMO=0` | Demo buttons off. Aadyam `python run.py --create-admin` (backend folder-il, venv python vechu). Puthiya database-il thudanguka |
| `DATABASE_URL` | MySQL-lekku: `mysql+pymysql://user:password@localhost/civic` (MySQL-il test cheythittilla) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | Email notification (test cheythittilla) |

Data fresh aakkaan: server nirthi `backend/data/` folder delete cheyyuka.

## Internet venda sthalangal
Aadyathe setup, map tiles (OpenStreetMap). Bakki ellaam local aanu.

## Mattoru computer-il
`civic-platform` folder copy cheyyuka (`backend/.venv`, `frontend/node_modules` ozhivaakki). Python 3.12, Node.js, Git venam. Aadyathe run-il ~600 MB download aakum.

## Code
- `backend/app/` API, rules (`logic.py`), AI (`ai.py`)
- `backend/tests/` tests: `.venv\Scripts\python -m pytest`
- `frontend/src/` React website; maattiyaal `npm run build`
- `ml/` training notebook
- Ultralytics YOLO AGPL-3.0 license aanu; commercial use-nu munpu nokkuka.
