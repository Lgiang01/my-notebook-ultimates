import { getApiBaseUrl } from "./health";

export interface Speaker {
  name: string;
  voice_id?: string;
  backstory?: string;
  personality?: string;
}

export interface SpeakerProfile {
  id: string;
  name: string;
  description?: string;
  speakers: Speaker[];
}

export interface EpisodeProfile {
  id: string;
  name: string;
  description?: string;
  speaker_config: string;
  language?: string;
  default_briefing: string;
  num_segments: number;
}

export interface DialogueEntry {
  speaker: string;
  dialogue: string;
}

export interface Episode {
  id: string;
  name: string;
  briefing?: string;
  episode_profile?: any;
  speaker_profile?: any;
  transcript?: { transcript: DialogueEntry[] };
  outline?: { segments: { name: string; description: string; size: string }[] };
  content?: string;
  audio_file?: string;
  created?: string;
  updated?: string;
}

export async function fetchPodcastProfiles(
  baseUrl: string = getApiBaseUrl()
): Promise<{ episode_profiles: EpisodeProfile[]; speaker_profiles: SpeakerProfile[] }> {
  const res = await fetch(`${baseUrl}/api/podcast/profiles`);
  if (!res.ok) {
    throw new Error(`Failed to fetch profiles: ${res.statusText}`);
  }
  return res.json();
}

export async function listPodcastEpisodes(
  baseUrl: string = getApiBaseUrl()
): Promise<Episode[]> {
  const res = await fetch(`${baseUrl}/api/podcast/episodes`);
  if (!res.ok) {
    throw new Error(`Failed to fetch episodes: ${res.statusText}`);
  }
  const data = await res.json();
  return data.episodes || [];
}

export async function getPodcastEpisode(
  id: string,
  baseUrl: string = getApiBaseUrl()
): Promise<Episode> {
  const res = await fetch(`${baseUrl}/api/podcast/episodes/${id}`);
  if (!res.ok) {
    throw new Error(`Failed to fetch episode: ${res.statusText}`);
  }
  return res.json();
}

export async function createPodcastEpisode(
  profileId: string,
  briefing?: string,
  contextPackId?: string,
  baseUrl: string = getApiBaseUrl()
): Promise<Episode> {
  const res = await fetch(`${baseUrl}/api/podcast/episodes`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      profile_id: profileId,
      briefing: briefing || null,
      context_pack_id: contextPackId || null,
    }),
  });
  if (!res.ok) {
    throw new Error(`Failed to create episode: ${res.statusText}`);
  }
  const data = await res.json();
  return {
    id: data.episode_id || data.id,
    name: data.name,
    briefing: data.briefing,
    ...data
  };
}

export async function generatePodcastAudio(
  id: string,
  baseUrl: string = getApiBaseUrl()
): Promise<{ status: string; audio_file: string }> {
  const res = await fetch(`${baseUrl}/api/podcast/episodes/${id}/generate-audio`, {
    method: "POST",
  });
  if (!res.ok) {
    throw new Error(`Failed to generate audio: ${res.statusText}`);
  }
  return res.json();
}

export function getPodcastAudioUrl(id: string, baseUrl: string = getApiBaseUrl()): string {
  return `${baseUrl}/api/podcast/episodes/${id}/audio`;
}
