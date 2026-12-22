# EcoTracker React frontend

The React client uses the existing FastAPI service. For local development, start the API at `http://127.0.0.1:8000`, then run `npm install` and `npm run dev` from this folder. Set `VITE_API_BASE_URL` in a local `.env` file only when the API is hosted at another address. `VITE_API_BASE_URL` is read when Vite builds the frontend.

## Deploy the frontend on Render

Keep the current FastAPI web service running. Create a separate **Static Site** in Render from this GitHub repository:

1. Choose **New → Static Site** and connect the EcoTracker repository.
2. Set **Root Directory** to `frontend`.
3. Set **Build Command** to `npm install && npm run build`.
4. Set **Publish Directory** to `dist`.
5. Add the environment variable `VITE_API_BASE_URL` with the public URL of the running FastAPI service, for example `https://your-api.onrender.com` (no trailing slash).
6. Add a rewrite rule: source `/*`, destination `/index.html`, action **Rewrite**. This keeps the client app working when a page is refreshed.
7. Deploy the static site, then open it and check the API status indicator, dashboard, Identify, Sightings, Alerts, and Species pages.

The React app calls the API directly from the browser. `VITE_API_KEY` is optional, but Vite embeds it in public client code. Do not put a private API credential there. If the backend requires a secret token, use a same-origin server proxy or change the API access design before exposing the token to browsers. The current API allows cross-origin requests; restrict allowed origins to the final Render frontend domain when you are ready to tighten deployment access.
