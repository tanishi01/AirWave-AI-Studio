Build with npm ci --prefix web && npm run build --prefix web and pip install -r requirements-cloud.txt.
Start with uvicorn cloud:app --host 0.0.0.0 --port $PORT from the repository root.
For local tests install httpx and run python smoke_cloud.py.
Camera video stays on the device. Tracking sends landmark coordinates over WebSocket.
Sessions and calibration stay in local storage. Export sends event data for temporary rendering.
The free build uses the original local sample generator and does not call a paid AI provider.
