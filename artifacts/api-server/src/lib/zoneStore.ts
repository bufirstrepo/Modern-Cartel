/**
 * War Zone / Friend Room registry (in-memory, v1).
 *
 * Zones are instanced PvP rooms (DESIGN.md §14.2):
 *   - Player cap: 16 per War Zone
 *   - Multiple parallel zones for overflow
 *   - Friend Rooms: private, host-configurable 4-16 cap
 */

export type ZoneType = "war_zone" | "trade_hall" | "friend_room";

export interface Zone {
  zone_id:      string;
  zone_type:    ZoneType;
  display_name: string;
  player_count: number;
  player_cap:   number;
  created_at:   string;
  is_active:    boolean;
}

const zones: Map<string, Zone> = new Map();
let zoneSeq = 0;

function generateId(type: ZoneType): string {
  zoneSeq += 1;
  return `${type}_${zoneSeq.toString().padStart(4, "0")}`;
}

// Seed two default public zones on startup
function seedPublicZones(): void {
  const now = new Date().toISOString();
  const wz: Zone = {
    zone_id:      "war_zone_0001",
    zone_type:    "war_zone",
    display_name: "War Zone Alpha",
    player_count: 0,
    player_cap:   16,
    created_at:   now,
    is_active:    true,
  };
  const th: Zone = {
    zone_id:      "trade_hall_0001",
    zone_type:    "trade_hall",
    display_name: "Global Trade Hall",
    player_count: 0,
    player_cap:   1000,
    created_at:   now,
    is_active:    true,
  };
  zones.set(wz.zone_id, wz);
  zones.set(th.zone_id, th);
}

seedPublicZones();

export function listZones(type?: ZoneType): Zone[] {
  const all = Array.from(zones.values()).filter((z) => z.is_active);
  return type ? all.filter((z) => z.zone_type === type) : all;
}

export function createFriendRoom(
  host_profile_id: string,
  display_name:    string,
  zone_type:       "trade_hall" | "war_zone",
  player_cap:      number,
): Zone {
  const id   = generateId("friend_room");
  const zone: Zone = {
    zone_id:      id,
    zone_type:    "friend_room",
    display_name,
    player_count: 0,
    player_cap:   Math.max(4, Math.min(16, player_cap)),
    created_at:   new Date().toISOString(),
    is_active:    true,
  };
  zones.set(id, zone);
  return zone;
}
