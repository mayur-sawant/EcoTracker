import { API_BASE_URL, apiHeaders, getApiErrorMessage } from "../lib/api/client";

export type Sighting = {
  id: number;
  observed_at: string;
  common_name: string;
  scientific_name: string;
  taxonomic_class: string;
  confidence: number;
  individual_count: number;
  status: string;
  status_code: string;
  observer: string | null;
  verified: boolean;
  notes: string | null;
};

export type SightingPage = {
  total: number;
  limit: number;
  offset: number;
  items: Sighting[];
};

export async function getSightings(
  query: string,
  limit: number,
  offset: number,
): Promise<SightingPage> {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });

  if (query.trim()) {
    params.set("q", query.trim());
  }

  const response = await fetch(
    `${API_BASE_URL}/api/v1/sightings?${params.toString()}`,
    { headers: apiHeaders() },
  );

  if (!response.ok) {
    throw new Error(await getApiErrorMessage(response));
  }

  return (await response.json()) as SightingPage;
}

export type Stats = {
  total_sightings: number;
  species_richness: number;
  threatened_sightings: number;
  open_alerts: number;
  top_species: Array<{ common_name: string; scientific_name: string; status_code: string; sightings: number; individuals: number }>;
  status_distribution: Array<{ code: string; status: string; sightings: number; color: string }>;
};

export async function getStats(query = ""): Promise<Stats> {
  const params = new URLSearchParams();
  if (query.trim()) params.set("q", query.trim());
  const suffix = params.size ? `?${params.toString()}` : "";
  const response = await fetch(`${API_BASE_URL}/api/v1/stats${suffix}`, { headers: apiHeaders() });
  if (!response.ok) throw new Error(await getApiErrorMessage(response));
  return (await response.json()) as Stats;
}

export type Species = {
  scientific_name: string;
  common_name: string;
  status: string;
  status_code: string;
  taxonomic_class: string;
  population: number | null;
};

export async function getSpecies(query: string): Promise<Species[]> {
  const params = new URLSearchParams({ q: query, limit: "100" });
  const response = await fetch(`${API_BASE_URL}/api/v1/species?${params}`, { headers: apiHeaders() });
  if (!response.ok) throw new Error(await getApiErrorMessage(response));
  return (await response.json()) as Species[];
}

export type Alert = {
  id: number;
  sighting_id: number;
  created_at: string;
  level: string;
  message: string;
  acknowledged: boolean;
  delivered: boolean;
};

export async function getAlerts(): Promise<Alert[]> {
  const response = await fetch(`${API_BASE_URL}/api/v1/alerts?limit=100`, { headers: apiHeaders() });
  if (!response.ok) throw new Error(await getApiErrorMessage(response));
  return (await response.json()) as Alert[];
}

export async function acknowledgeAlert(id: number): Promise<Alert> {
  const response = await fetch(`${API_BASE_URL}/api/v1/alerts/${id}/ack`, { method: "POST", headers: apiHeaders() });
  if (!response.ok) throw new Error(await getApiErrorMessage(response));
  return (await response.json()) as Alert;
}


export type SightingUpdate = {
  common_name?: string;
  scientific_name?: string;
  observer?: string;
  notes?: string;
  individual_count?: number;
  verified?: boolean;
};

export async function updateSighting(
  id: number,
  changes: SightingUpdate,
): Promise<Sighting> {
  const response = await fetch(`${API_BASE_URL}/api/v1/sightings/${id}`, {
    method: "PATCH",
    headers: {
      ...Object.fromEntries(apiHeaders({ "Content-Type": "application/json" })),
    },
    body: JSON.stringify(changes),
  });

  if (!response.ok) {
    throw new Error(await getApiErrorMessage(response));
  }

  return (await response.json()) as Sighting;
}

export async function getSightingImage(id: number): Promise<Blob> {
  const response = await fetch(`${API_BASE_URL}/api/v1/sightings/${id}/image`, {
    headers: apiHeaders(),
  });
  if (!response.ok) throw new Error(await getApiErrorMessage(response));
  return response.blob();
}
