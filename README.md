# SafeWay.NET – starter (hackathon Cassini)
## Rulare
1. Backend: `cd backend && pip install -r requirements.txt && uvicorn main:app --host 0.0.0.0 --port 8000`
   Opțional (CNN inundații): `pip install -r requirements-ml.txt`, pune date în `backend/data/`, rulează `python flood_cnn/train.py`.
2. App (MOBILĂ, nu web): `cd app && npm install && npx expo start`, apoi scanează codul QR cu **Expo Go** pe telefon. Nu apăsa `w`. Setează IP-ul backend în `app/src/api.js` (BASE). Fără backend merg date demo.
## Ce e gata
Fluxul din schițe, o pagină per fișier în `app/src/screens/`: Home(1) → Auth(2) → Plans(3) → Payment(4) → Dashboard(5) → Predictions / Gps → GpsRoute, plus Account. Sign up trece prin Plans+Payment; Log in merge direct în Dashboard. Rută sigură = OSRM (alternative) + alegerea rutei care evită zonele de risc.
## TODO
- Zone de risc reale din Copernicus EMS / Sentinel Hub (`backend/main.py`, HAZARDS) + strat satelit pe hartă (`Main.js`)
- Model ML predicții (inundații/cutremure) din repo-urile GitHub
- Galileo: telefonul îl folosește automat prin GNSS; pentru precizie/OSNMA vezi EUSPA
- Auth real (Firebase/Supabase), plăți (Stripe), export CSV predicții, alerte push

## Predicții (backend/predictors)
- Inundații: precipitații + debit râuri (Open-Meteo/GloFAS) – euristică de calibrat. CNN MobileNet opțional (`flood_cnn/`), ideea din repo-ul nanditha213/Natural-Disaster-Prediction.
- Incendii: indice din vreme (temperatură, umiditate, vânt, ploaie).
- Cutremure: activitate recentă USGS (nu predicție – cutremurele nu pot fi prezise).
- Segmentare inundații din satelit (U-Net): conceptul din cursul NVIDIA (repo Pray-d); necesită GPU + date (Sen1Floods11/UNOSAT), nu e inclus.
