# SafeWay.NET

A humanitarian logistics prototype developed for the CASSINI Hackathon. SafeWay.NET combines mobile positioning, hazard information and route evaluation to support emergency logistics and evacuation planning.

## Technology stack

- React Native and Expo — mobile application
- Python and FastAPI — backend REST API
- OSRM / OpenStreetMap — road routing
- GNSS — mobile positioning
- Open-Meteo / GloFAS — experimental hazard predictions

## Prerequisites

- Git
- Python 3.13 (tested development version)
- Node.js LTS and npm
- Expo Go on an Android or iOS phone, compatible with the project's Expo SDK
- Internet access and a network allowing communication between the phone and computer

The commands below are for Windows PowerShell.

## 1. Clone the repository

```powershell
git clone https://github.com/Ale-cutie/SafeWay.NET.git
cd SafeWay.NET
```

If you already cloned the repository, open your existing project folder instead.

## 2. Start the backend (Terminal 1)

From the project root:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If the routing module reports missing Shapely or PyProj dependencies, install them:

```powershell
python -m pip install shapely pyproj
```

Start the API:

```powershell
Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Open http://localhost:8000/docs on your computer to verify the API is running.

Keep this terminal open.

If PowerShell blocks virtual environment activation, use `.\.venv\Scripts\python.exe` instead of `python` in the installation and Uvicorn commands.

## 3. Configure the mobile application (Terminal 2)

Open a second terminal in the project root:

```powershell
cd app
npm install
ipconfig
```

Find the IPv4 address of the active Wi-Fi adapter (or the active network adapter if using Ethernet).

Create or edit `app/.env`:

```env
EXPO_PUBLIC_API_URL=http://192.168.1.100:8000
```

Replace `192.168.1.100` with your actual computer IP address. Do not use `localhost` on a physical phone.

Connect your phone and computer to the same network. On your phone's browser, open `http://YOUR_IP:8000/docs` to verify that the backend is reachable.

## 4. Start Expo

From the `app` directory:

```powershell
npx expo start --clear --lan
```

Scan the QR code using Expo Go on Android or the camera on iOS. Grant location permissions when prompted.

Keep both terminals running. The application is intended for mobile devices; do not press `w` to launch the web version.

## 5. Test the application

1. Open the GPS screen and grant location access.
2. Search for a destination, such as Giurgiu.
3. Select the destination and wait for the route calculation.
4. Check the displayed route, distance, duration and destination marker.
5. Select another city, such as Bacău, and verify that the previous route is replaced.

The current prototype may display demo or unverified hazard data. A route recommendation is not a guarantee of safety.

## Troubleshooting

### Expo Go stays on the loading screen

Public Wi-Fi networks may prevent devices from communicating with each other. Connect the laptop to a phone hotspot or a different network and restart Expo. Update the backend IP in `.env` whenever the network changes.

Alternatively, try:

```powershell
npx expo start --clear --tunnel
```

The Expo tunnel does not expose the FastAPI backend; the phone still needs access to the API address.

### Routing error: fetch failed / request canceled

- Confirm that Uvicorn is running.
- Verify the IP in `app/.env` and open the API `/docs` page from the phone.
- Restart Expo after editing `.env`.
- Check the backend terminal for routing errors and confirm internet access to OSRM.
- Allow incoming connections to Python and Node.js on the trusted development network if Windows Firewall is blocking them.

### SSL / virtual_file.log permission error

Stop the backend, then run:

```powershell
Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### Expo dependency or port problems

From `app/`:

```powershell
npx expo-doctor
```

If port 8081 is occupied, stop the old Expo instance or use:

```powershell
npx expo start --clear --lan --port 8082
```

You can check Metro connectivity from the phone by opening `http://YOUR_IP:8082/status` (use the actual Metro port). The expected response is `packager-status:running`.

## Project structure

```text
SafeWay.NET/
├── app/                  # Expo mobile application
│   ├── src/
│   ├── package.json
│   └── .env              # Local API configuration
├── backend/              # FastAPI backend
│   ├── main.py
│   └── requirements.txt
├── .gitignore
└── README.md
```

Do not commit `.env`, virtual environments, `node_modules`, credentials or API keys.

## Current limitations

- Hazard predictions are experimental; demo data must not be presented as verified disaster observations.
- Direct operational integration of satellite-derived hazard polygons is not confirmed. Galileo provides positioning, not Earth observation imagery.
- OSRM provides candidate routes; the prototype evaluates available candidates rather than guaranteeing a globally safest route.
- This is a hackathon prototype, not a certified emergency navigation system. Follow official emergency instructions and road closures.
