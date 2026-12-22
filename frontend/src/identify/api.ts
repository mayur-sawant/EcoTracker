import { API_BASE_URL, apiHeaders, getApiErrorMessage } from "../lib/api/client";

export type IdentifyOptions = {
  observer: string;
  notes: string;
  latitude?: number;
  longitude?: number;
  save: boolean;
};

export type Candidate = {
  common_name: string;
  scientific_name: string;
  confidence: number;
};

export type IdentificationResult = {
  identification: {
    is_animal: boolean;
    common_name: string;
    scientific_name: string;
    confidence: number;
    taxonomic_class: string;
    individual_count: number;
    description: string;
    habitat: string;
    diet: string;
    distinguishing_features: string[];
    threats: string[];
    estimated_iucn_status: string;
    alternatives: Candidate[];
  };
  conservation: {
    status: string;
    status_code: string;
    population: number | null;
    match_type: string;
  };
  sighting: { id: number } | null;
  alert: { level: string; message: string } | null;
  from_cache: boolean;
  detector: string;
  observed_at: string;
  warnings: string[];
};

export async function identifyImage(
  image: File,
  options: IdentifyOptions,
): Promise<IdentificationResult> {
  const form = new FormData();

  form.append("image", image);
  form.append("observer", options.observer);
  form.append("notes", options.notes);
  form.append("save", String(options.save));

  if (options.latitude !== undefined) {
    form.append("latitude", String(options.latitude));
  }

  if (options.longitude !== undefined) {
    form.append("longitude", String(options.longitude));
  }

  const response = await fetch(`${API_BASE_URL}/api/v1/identify`, {
    method: "POST",
    headers: apiHeaders(),
    body: form,
  });

  if (!response.ok) {
    throw new Error(await getApiErrorMessage(response));
  }

  return (await response.json()) as IdentificationResult;
}
