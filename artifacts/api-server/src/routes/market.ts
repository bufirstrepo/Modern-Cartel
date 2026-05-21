/**
 * /api/market — T3 supply/demand endpoints.
 *
 * GET  /api/market/t3
 *   Returns the full T3 factor map for all tracked drug/city pairs.
 *   Response: { t3: { [cityId]: { [drugId]: factor } } }
 *
 * POST /api/market/trade
 *   Report a completed buy or sell.  Updates T3 in place.
 *   Body:     { profile_id, city_id, drug_id, qty, is_buy }
 *   Response: { ok: true, factor: <new factor> }
 */

import { Router } from "express";
import { getT3Map, reportTrade } from "../lib/t3Store";

const router = Router();

router.get("/t3", (_req, res) => {
  res.json({ t3: getT3Map() });
});

router.post("/trade", (req, res) => {
  const { city_id, drug_id, qty, is_buy } = req.body as {
    profile_id?: string;
    city_id:     string;
    drug_id:     string;
    qty:         number;
    is_buy:      boolean;
  };

  if (!city_id || !drug_id || typeof qty !== "number" || typeof is_buy !== "boolean") {
    res.status(400).json({ error: "city_id, drug_id, qty, is_buy are required" });
    return;
  }
  if (qty <= 0 || !Number.isFinite(qty)) {
    res.status(400).json({ error: "qty must be a positive finite number" });
    return;
  }

  reportTrade(city_id, drug_id, qty, is_buy);

  // Return the new factor for this pair so the client can update its local cache
  const newFactor = getT3Map()[city_id]?.[drug_id] ?? 1.0;
  res.json({ ok: true, factor: newFactor });
});

export default router;
