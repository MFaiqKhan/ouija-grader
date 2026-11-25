// The only code that turns numbers into text (ouija-board requirements F1, F2).
// pct() matches ui/build_data.py's pct(): round to 0.1%, half up, drop a trailing ".0".
// Data is stored to 4 decimals, so the rounding is done on whole ten-thousandths and no
// float error can move a value across a rounding boundary.

import { FMT } from "./layout.js";

/** Share in [0, 1] as "7.5%", "97.5%", "99%". */
export function pct(x) {
  const units = Math.round(x * FMT.unitsPerOne);
  const tenths = Math.floor((units + FMT.halfUp) / FMT.unitsPerTenth);
  const whole = Math.floor(tenths / FMT.tenthsPerPercent);
  const frac = tenths % FMT.tenthsPerPercent;
  return (frac === 0 ? `${whole}` : `${whole}.${frac}`) + "%";
}

/** Steps, counts and answers as integers. */
export function int(n) {
  return `${Math.round(n)}`;
}
