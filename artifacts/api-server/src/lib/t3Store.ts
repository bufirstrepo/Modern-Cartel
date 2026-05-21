/**
 * In-memory T3 supply/demand store.
 *
 * The master server tracks aggregate buys and sells per drug/city.
 * Every trade nudges the factor; a 5-minute decay tick drifts it back toward 1.0.
 *
 * T3 design (DESIGN.md §14.3):
 *   - factor range: T3_FACTOR_MIN (0.7) … T3_FACTOR_MAX (1.5)
 *   - buying pushes factor up, selling pushes it down
 *   - DELTA_PER_UNIT = 0.0001 per unit traded
 *   - DECAY_RATE     = 0.05  (5 % of deviation per tick)
 */

const T3_FACTOR_MIN  = 0.7;
const T3_FACTOR_MAX  = 1.5;
const DELTA_PER_UNIT = 0.0001;
const DECAY_RATE     = 0.05;
const TICK_MS        = 5 * 60 * 1000; // 5 minutes

// t3Map[cityId][drugId] = factor
const t3Map: Map<string, Map<string, number>> = new Map();

function key(cityId: string, drugId: string): string {
  return `${cityId}::${drugId}`;
}

function getFactor(cityId: string, drugId: string): number {
  return t3Map.get(cityId)?.get(drugId) ?? 1.0;
}

function setFactor(cityId: string, drugId: string, factor: number): void {
  if (!t3Map.has(cityId)) {
    t3Map.set(cityId, new Map());
  }
  const clamped = Math.max(T3_FACTOR_MIN, Math.min(T3_FACTOR_MAX, factor));
  t3Map.get(cityId)!.set(drugId, clamped);
}

/**
 * Report one buy or sell transaction — nudges the T3 factor.
 */
export function reportTrade(
  cityId: string,
  drugId: string,
  qty: number,
  isBuy: boolean,
): void {
  const current   = getFactor(cityId, drugId);
  const direction = isBuy ? 1 : -1;
  const newFactor = current + direction * DELTA_PER_UNIT * qty;
  setFactor(cityId, drugId, newFactor);
}

/**
 * Return the full T3 map as a plain object.
 * Shape: { cityId: { drugId: factor } }
 */
export function getT3Map(): Record<string, Record<string, number>> {
  const result: Record<string, Record<string, number>> = {};
  for (const [cityId, drugMap] of t3Map.entries()) {
    result[cityId] = {};
    for (const [drugId, factor] of drugMap.entries()) {
      result[cityId][drugId] = factor;
    }
  }
  return result;
}

/**
 * Decay all factors toward 1.0 by DECAY_RATE × (factor - 1.0).
 * Called on a 5-minute interval.
 */
function decayAll(): void {
  for (const [cityId, drugMap] of t3Map.entries()) {
    for (const [drugId, factor] of drugMap.entries()) {
      const delta     = (factor - 1.0) * DECAY_RATE;
      const newFactor = factor - delta;
      setFactor(cityId, drugId, newFactor);
    }
  }
}

// Start decay ticker
setInterval(decayAll, TICK_MS);
