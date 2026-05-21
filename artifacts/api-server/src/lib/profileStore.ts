/**
 * In-memory player profile registry.
 * The master server is the authority for nuclear_badges and total_lifetime_earnings.
 * All other fields use last-write-wins on sync (DESIGN.md §14.1).
 */

export interface ServerProfile {
  profile_id:               string;
  player_name:              string;
  portrait_id:              number;
  total_lifetime_earnings:  number;
  nuclear_badges:           string[];
  runs_completed:           number;
  registered_at:            string; // ISO
  last_seen:                string; // ISO
}

const profiles: Map<string, ServerProfile> = new Map();

export function registerOrUpdate(
  profile_id:   string,
  player_name:  string,
  portrait_id:  number,
): ServerProfile {
  const now = new Date().toISOString();
  if (profiles.has(profile_id)) {
    const existing      = profiles.get(profile_id)!;
    existing.player_name = player_name;
    existing.portrait_id = portrait_id;
    existing.last_seen   = now;
    return existing;
  }
  const fresh: ServerProfile = {
    profile_id,
    player_name,
    portrait_id,
    total_lifetime_earnings: 0,
    nuclear_badges:          [],
    runs_completed:          0,
    registered_at:           now,
    last_seen:               now,
  };
  profiles.set(profile_id, fresh);
  return fresh;
}

export function getProfile(profile_id: string): ServerProfile | undefined {
  return profiles.get(profile_id);
}

export function getLeaderboard(
  sortBy: "earnings" | "kills" | "wipes" = "earnings",
  limit  = 20,
): ServerProfile[] {
  const all = Array.from(profiles.values());
  // Sort by total_lifetime_earnings (only field tracked server-side in v1)
  all.sort((a, b) => b.total_lifetime_earnings - a.total_lifetime_earnings);
  return all.slice(0, limit);
}
