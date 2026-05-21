/**
 * /api/profile — Player profile registration and retrieval.
 *
 * POST /api/profile/register
 *   Register or update a player profile.
 *   Body:     { profile_id, player_name, portrait_id }
 *   Response: { profile }
 *
 * GET  /api/profile/:profile_id
 *   Retrieve a player's server-side profile.
 *   Response: { profile }
 *
 * GET  /api/profile/leaderboard
 *   Top 20 richest players (server-tracked lifetime earnings).
 *   Response: { leaderboard: [...] }
 */

import { Router } from "express";
import { registerOrUpdate, getProfile, getLeaderboard } from "../lib/profileStore";

const router = Router();

router.post("/register", (req, res) => {
  const { profile_id, player_name, portrait_id } = req.body as {
    profile_id:  string;
    player_name: string;
    portrait_id: number;
  };

  if (!profile_id || !player_name || typeof portrait_id !== "number") {
    res.status(400).json({ error: "profile_id, player_name, portrait_id are required" });
    return;
  }
  if (portrait_id < 1 || portrait_id > 24) {
    res.status(400).json({ error: "portrait_id must be 1-24" });
    return;
  }

  const profile = registerOrUpdate(profile_id, player_name, portrait_id);
  res.json({ profile });
});

router.get("/leaderboard", (_req, res) => {
  res.json({ leaderboard: getLeaderboard("earnings", 20) });
});

router.get("/:profile_id", (req, res) => {
  const profile = getProfile(req.params.profile_id);
  if (!profile) {
    res.status(404).json({ error: "Profile not found" });
    return;
  }
  res.json({ profile });
});

export default router;
