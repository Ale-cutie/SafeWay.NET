# SafeWay.NET

### Satellite-powered humanitarian logistics and disaster response

SafeWay.NET is a mobile application designed to support humanitarian
organizations, public institutions and emergency response teams in
planning transportation, delivering essential supplies and organizing
evacuations in areas affected by natural disasters and other crises.

The application combines satellite data, GNSS positioning, environmental
risk assessment and intelligent route planning to support informed
decision-making.

Developed during the CASSINI Hackathon.

---

## Key Features

- Real-time GPS/GNSS positioning
- Interactive mobile map
- Destination search and geocoding
- Intelligent route planning
- Alternative route evaluation
- Hazard detection and visualization
- Environmental risk predictions
- Route distance and estimated travel time
- Risk-based route assessment
- Integration with satellite and environmental data sources
- Centralized cloud-hosted backend
- Cross-platform mobile application for Android and iOS

---

## Technologies Used

### Frontend

- React Native
- Expo SDK 58
- Expo Go
- React Navigation
- React Native Maps
- Expo Location
- JavaScript

### Backend

- Python 3.13.3
- FastAPI
- Uvicorn
- HTTPX
- Shapely
- PyProj
- NumPy
- Python Dotenv
- Pytest

### Geospatial and Environmental Technologies

- Copernicus Earth Observation data
- Galileo-compatible GNSS positioning
- OpenStreetMap road network
- OSRM (Open Source Routing Machine)
- Environmental and meteorological data

Satellite data integration and environmental risk prediction are
under active development.

### Cloud Infrastructure

- Render – backend hosting
- Expo Tunnel – remote mobile application development
- GitHub – version control and team collaboration

---

## System Architecture

```mermaid
flowchart TD
    A[Mobile Application - Expo Go]
    B[Expo Tunnel]
    C[Metro Development Server]
    D[FastAPI Backend - Render]
    E[OSRM Routing Service]
    F[Environmental Data Sources]
    G[Hazard and Risk Assessment]
    H[GNSS Positioning]

    C --> B
    B --> A
    H --> A
    A <--> D
    D <--> E
    F --> G
    G --> D
```

The frontend communicates with the cloud-hosted FastAPI backend
through HTTPS.

The Expo Tunnel allows developers to access the mobile application
without requiring their phones and computers to be connected to
the same local network.

---

## Project Structure

```text
SafeWay.NET/
│
├── app/
│   ├── src/
│   │   ├── screens/
│   │   │   ├── Gps.js
│   │   │   ├── GpsRoute.js
│   │   │   └── ...
│   │   ├── api.js
│   │   └── ...
│   ├── app.json
│   ├── package.json
│   ├── package-lock.json
│   └── .env
│
├── backend/
│   ├── main.py
│   ├── routing.py
│   ├── test_routing.py
│   ├── requirements.txt
│   └── ...
│
├── .gitignore
└── README.md
```

---

## Getting Started

### Prerequisites

Make sure the following tools are installed:

- Git
- Node.js and npm
- Python 3.13.3 (for local backend development)
- Visual Studio Code or another code editor
- Expo Go on your mobile device
- An Expo account
- An active internet connection

Expo Go must support the Expo SDK version used by the project.

---

## 1. Clone the Repository

```bash
git clone https://github.com/Ale-cutie/SafeWay.NET.git
cd SafeWay.NET
```

If the repository is already cloned, update your local copy:

```bash
git pull origin main
```

---

## 2. Install Frontend Dependencies

Navigate to the mobile application directory:

```bash
cd app
```

Install the required dependencies:

```bash
npm ci
```

Check the Expo configuration:

```bash
npx expo-doctor
```

---

## 3. Configure Environment Variables

Create a `.env` file inside the `app` directory:

```text
SafeWay.NET/app/.env
```

Add the following environment variable:

```env
EXPO_PUBLIC_API_URL=https://safeway-net.onrender.com
```

Replace the URL with the actual Render service URL if it differs.

Do not add `/docs` or another API endpoint to the base URL.

All team members should use the same backend URL.

The `.env` file should not be committed to GitHub.

Note that environment variables prefixed with `EXPO_PUBLIC_` are
included in the client application and must not contain secrets.

---

## 4. Authenticate with Expo

From the `app` directory, log in to your Expo account:

```bash
npx expo login
```

Verify that the authentication was successful:

```bash
npx expo whoami
```

The command should display your Expo username.

Logging in through the Expo website or the Expo Go mobile
application does not necessarily authenticate the Expo CLI.

Each developer can use their own Expo account.

---

## 5. Start the Mobile Application

Start Expo using tunnel mode:

```bash
npx expo start --go --tunnel
```

For the first launch, or after changing environment variables,
clear the Metro cache:

```bash
npx expo start --go --tunnel --clear
```

Once the tunnel is established:

1. Open Expo Go on your mobile device.
2. Scan the QR code displayed in the terminal.
3. Wait for the JavaScript bundle to load.
4. Grant location permissions when requested.
5. Start using the application.

The mobile device and the development computer do not need to
be connected to the same Wi-Fi network.

The computer running the Expo development server must remain
online while the application is being tested.

---

## Cloud-Hosted Backend

The FastAPI backend is hosted on Render.

This allows all team members to use the same backend without
running a separate Python server on their computers.

### Backend URL

```text
https://safeway-net.onrender.com
```

Use the actual URL displayed in the Render dashboard.

### API Documentation

```text
https://safeway-net.onrender.com/docs
```

The Swagger interface can be used to inspect and test
the available API endpoints.

### Main API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/hazards` | Retrieve available hazard zones |
| GET | `/hazard-status` | Retrieve hazard data status |
| GET | `/predictions` | Retrieve environmental risk predictions |
| POST | `/route` | Calculate and evaluate route alternatives |
| POST | `/predict/flood-image` | Flood image prediction |
| GET | `/docs` | Interactive API documentation |

Some endpoints and data sources are still under development.

---

## Render Deployment Configuration

The backend is deployed as a Render Web Service connected
to the GitHub repository.

### Service Settings

| Setting | Value |
|---------|-------|
| Repository | Ale-cutie/SafeWay.NET |
| Branch | main |
| Root Directory | backend |
| Runtime | Python |
| Python Version | 3.13.3 |
| Build Command | pip install -r requirements.txt |

### Start Command

```bash
python -u -m uvicorn main:app --host 0.0.0.0 --port $PORT --log-level debug
```

### Environment Variables

Configure the following variable in the Render dashboard:

```env
PYTHON_VERSION=3.13.3
```

Any additional API keys or credentials required by the backend
must be configured securely in the Render Environment section.

Never commit private API keys to GitHub.

### Backend Dependencies

The `backend/requirements.txt` file includes:

```text
fastapi
uvicorn
httpx
python-multipart
shapely
pyproj
pytest
python-dotenv
```

Whenever a new Python library is introduced, it must also be
added to `requirements.txt`.

Render installs the dependencies from this file during deployment.

### Automatic Deployment

When automatic deployment is enabled, changes pushed to the
`main` branch trigger a new backend deployment.

A deployment can also be triggered manually from the
Render dashboard.

---

## Render Free Tier

When using the free Render instance, the backend may enter
an idle state after a period of inactivity.

The first request after inactivity may take longer than usual.

Before testing or demonstrating the application, open:

```text
https://safeway-net.onrender.com/docs
```

Wait until the Swagger documentation becomes available.

This ensures that the backend is running before opening
the mobile application.

---

## Local Backend Development (Optional)

Running the backend locally is no longer required for normal
mobile application testing.

However, developers working on backend functionality can
still run a local instance.

From the project root:

```bash
cd backend
```

Create a Python virtual environment:

```bash
python -m venv .venv
```

### Windows PowerShell

```powershell
.\.venv\Scripts\Activate.ps1
```

### Linux / macOS

```bash
source .venv/bin/activate
```

Install the dependencies:

```bash
python -m pip install -r requirements.txt
```

Start the backend:

```bash
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

The local API documentation is available at:

```text
https://safeway-net.onrender.com/docs
```

To connect a physical mobile device to the local backend,
temporarily configure the frontend `.env` file with an
address accessible from that device.

For example:

```env
EXPO_PUBLIC_API_URL=https://safeway-net.onrender.com
```

Replace the IP address with the development computer's
actual local IP address.

Both devices must be able to communicate over the network.

Restore the Render URL when local testing is complete.

---

## GPS and GNSS Positioning

SafeWay.NET uses the mobile device's location services
through Expo Location.

The application can:

- Retrieve the current geographical position
- Monitor location changes
- Display the user's location on the map
- Display estimated positioning accuracy
- Use the current position as the route starting point
- Search and select a destination

The mobile device may use Galileo and other GNSS
constellations depending on its hardware and operating system.

Expo Location does not independently guarantee or identify
which satellite constellation provides each position fix.

---

## Intelligent Route Planning

SafeWay.NET uses OSRM to generate road-based route alternatives.

The backend evaluates the available routes using geographical
hazard information.

### Route Evaluation Process

1. Retrieve the user's current position.
2. Retrieve the selected destination coordinates.
3. Request available routes from OSRM.
4. Convert route coordinates into geographical geometries.
5. Compare routes with available hazard zones.
6. Evaluate intersections and environmental risks.
7. Rank available route alternatives.
8. Return route geometry, distance, duration and risk status.
9. Display the selected route on the mobile map.

### Route Information

The application displays:

- Route geometry
- Starting point
- Destination
- Total distance in kilometers
- Estimated travel time
- Available risk information
- Route verification status

Travel times shorter than one hour are displayed in minutes.

Examples:

```text
45 min
1 h
2 h 35 min
```

---

## Hazard Visualization

The application supports the visualization of geographical
risk areas, including:

- Circular hazard zones
- Polygon-based hazard zones
- Environmental prediction locations
- Potential flood risk areas
- Potential wildfire risk areas

Red circles are used to highlight prediction locations
and potential hazard areas.

Prediction visualization circles may use illustrative
radii and should not be interpreted as verified
disaster boundaries.

---

## Route Safety Status

The backend distinguishes between different route
assessment results.

### Unverified Route

The route was calculated successfully, but available
hazard information is insufficient to verify its safety.

### Review Required

The route requires further assessment before it can
be considered suitable for operational use.

### No Acceptable Route

No available route satisfies the current hazard
assessment criteria.

SafeWay.NET does not assume that a route is safe simply
because no hazard intersection was detected.

The current prototype may use demonstration hazard data.

---

## Testing

### Backend Tests

Navigate to the backend directory:

```bash
cd backend
```

Run the tests:

```bash
python -m pytest -v
```

The routing tests evaluate geographical hazard
intersection and route assessment functionality.

### Frontend Validation

Navigate to the application directory:

```bash
cd app
```

Check dependencies and configuration:

```bash
npx expo-doctor
```

Generate an Android test bundle:

```bash
npx expo export --platform android --output-dir .expo/export-test
```

A successful export confirms that the JavaScript bundle
can be generated, but does not guarantee that every
runtime feature works correctly.

### Manual Testing Checklist

- [ ] Backend API is accessible through Render
- [ ] Swagger documentation loads correctly
- [ ] Expo CLI authentication is successful
- [ ] Expo Tunnel connects successfully
- [ ] Application opens in Expo Go
- [ ] Interactive map loads
- [ ] Location permissions work
- [ ] Current GPS position is displayed
- [ ] Destination search works
- [ ] Route calculation works
- [ ] Route distance is displayed correctly
- [ ] Travel time is formatted correctly
- [ ] Hazard zones are displayed
- [ ] Environmental predictions are displayed
- [ ] Route assessment status is displayed

---

## Troubleshooting

### Expo Reports "Not Logged In"

If Expo displays:

```text
Couldn't create a signed tunnel URL for this project.
You're not logged in to your Expo account.
```

Navigate to the `app` directory and run:

```bash
npx expo logout
npx expo login
npx expo whoami
```

Make sure the last command displays your username.

Then restart Expo:

```bash
npx expo start --go --tunnel --clear
```

### Expo Authentication Does Not Persist

On Windows, check whether an environment token is present:

```powershell
Test-Path Env:EXPO_TOKEN
```

If an unwanted token is overriding the local session,
remove it from the current PowerShell session:

```powershell
Remove-Item Env:EXPO_TOKEN
```

If authentication still fails, back up the local Expo
configuration directory:

```powershell
Rename-Item "$env:USERPROFILE\.expo" ".expo-backup-$(Get-Date -Format yyyyMMddHHmmss)"
```

Only run this command if the `.expo` directory exists.

Authenticate again:

```bash
npx expo login
npx expo whoami
```

This does not modify the GitHub repository.

### Expo Tunnel Connection Failure

If the standard tunnel cannot be established,
ngrok can be used as an alternative:

```bash
npx expo start --go --tunnel ngrok --clear
```

If required, install the ngrok dependency:

```bash
npm install -g @expo/ngrok
```

If ngrok reports:

```text
CommandError: ngrok tunnel took too long to connect.
```

Check the internet connection, firewall and network
restrictions.

On Windows:

```powershell
Test-NetConnection api.expo.dev -Port 443
Test-NetConnection connect.ngrok-agent.com -Port 443
```

If possible, try another network or a mobile hotspot.

### Application Fails to Load

Clear the Metro cache:

```bash
npx expo start --go --tunnel --clear
```

If the problem persists, reinstall the dependencies:

```bash
npm ci
npx expo-doctor
```

Verify that Expo Go supports the project's Expo SDK.

### Backend Connection Failed

Check that:

- The Render service is running.
- The API documentation is accessible.
- The frontend `.env` contains the correct backend URL.
- The backend has finished waking up from its idle state.
- Expo has been restarted after changing `.env`.

### Render Deployment Failed

Open the Render deployment logs and inspect
the Python traceback.

If the following error appears:

```text
ModuleNotFoundError: No module named 'dotenv'
```

Make sure `backend/requirements.txt` includes:

```text
python-dotenv
```

Commit the updated dependency file and deploy again.

### Route Calculation Failed

Verify that:

- The backend is accessible.
- The starting position is valid.
- The destination coordinates are valid.
- The OSRM routing service is available.
- The device has an active internet connection.

The public OSRM service is suitable for prototype testing
but should not be treated as a guaranteed production service.

---

## Team Development Workflow

Before starting development:

```bash
git pull origin main
```

Create a separate branch for your feature:

```bash
git checkout -b feature/your-feature-name
```

After implementing your changes:

```bash
git add .
git commit -m "Describe your changes"
git push -u origin feature/your-feature-name
```

Create a pull request on GitHub and merge the changes
after review.

Backend changes merged into the main branch can be
automatically deployed to Render.

Frontend changes become available when the development
server loads the updated source code.

Each developer should maintain their own local
environment configuration.

---

## Daily Development Quick Start

For team members who have already completed the initial setup:

```bash
git pull origin main
cd app
npm ci
npx expo whoami
npx expo start --go --tunnel
```

Scan the QR code using Expo Go.

There is no need to:

- Start the backend locally
- Run ipconfig
- Update the local backend IP address
- Connect the phone and computer to the same Wi-Fi network

The backend is shared through Render.

---

## Potential Use Cases

- Humanitarian aid transportation
- Emergency evacuation planning
- Disaster response coordination
- Flood risk assessment
- Wildfire risk assessment
- Emergency supply distribution
- Infrastructure accessibility assessment
- Environmental monitoring
- Institutional logistics planning

---

## Business Model

SafeWay.NET is designed as a potential subscription-based
platform for:

- Humanitarian organizations
- Non-governmental organizations
- Public institutions
- Emergency response organizations
- Logistics operators
- Civil protection authorities

Potential premium features include advanced environmental
analytics, institutional dashboards, automated alerts,
historical risk analysis and enhanced route assessment.

---

## Repository

https://github.com/Ale-cutie/SafeWay.NET

---

## Project Status

Under active development.

Developed for the CASSINI Hackathon.

**SafeWay.NET — Smarter routes for safer humanitarian operations.**