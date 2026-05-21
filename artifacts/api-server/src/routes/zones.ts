/**
 * /api/zones — War Zone and Friend Room management.
 *
 * GET  /api/zones
 *   List active zones (optionally filtered by type).
 *   Query:    ?type=war_zone | trade_hall | friend_room
 *   Response: { zones: [...] }
 *
 * POST /api/zones/friend-room
 *   Create a new Friend Room.
 *   Body:     { host_profile_id, display_name, zone_type, player_cap }
 *   Response: { zone }
 */

import { Router } from "express";
import { listZones, createFriendRoom, type ZoneType } from "../lib/zoneStore";

const router = Router();

router.get("/", (req, res) => {
  const type = req.query.type as ZoneType | undefined;
  const validTypes: ZoneType[] = ["war_zone", "trade_hall", "friend_room"];
  if (type && !validTypes.includes(type)) {
    res.status(400).json({ error: `type must be one of: ${validTypes.join(", ")}` });
    return;
  }
  res.json({ zones: listZones(type) });
});

router.post("/friend-room", (req, res) => {
  const { host_profile_id, display_name, zone_type, player_cap } = req.body as {
    host_profile_id: string;
    display_name:    string;
    zone_type:       "trade_hall" | "war_zone";
    player_cap:      number;
  };

  if (!host_profile_id || !display_name || !zone_type || typeof player_cap !== "number") {
    res.status(400).json({ error: "host_profile_id, display_name, zone_type, player_cap required" });
    return;
  }
  if (!["trade_hall", "war_zone"].includes(zone_type)) {
    res.status(400).json({ error: "zone_type must be trade_hall or war_zone" });
    return;
  }

  const zone = createFriendRoom(host_profile_id, display_name, zone_type, player_cap);
  res.json({ zone });
});

export default router;
