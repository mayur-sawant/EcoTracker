import { API_BASE_URL, getApiErrorMessage } from "../lib/api/client";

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
  );

  if (!response.ok) {
    throw new Error(await getApiErrorMessage(response));
  }

  return (await response.json()) as SightingPage;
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
      "Content-Type": "application/json",
    },
    body: JSON.stringify(changes),
  });

  if (!response.ok) {
    throw new Error(await getApiErrorMessage(response));
  }

  return (await response.json()) as Sighting;
}