// Hand-built geometry of the Altolite AI emblem (design units: the letter A is ~100 units tall, y grows downwards).
// Everything is drawn with smooth cubic Beziers / straight edges; corners are softened by a round-joined outline
// (STROKE) painted in the same colour. No raster tracing involved.
//
//   wing : three compact feathers fanning up-left from the left leg of the "A"
//   a    : the letter A (two legs, flat apex), the rising-arc crossbar, and the right vertex that flows into the
//          profile of a bird's head (beak pointing right, eye as a hole)
const STROKE = 2.2;

// Left leg (flat apex roof at y=8) and right leg, symmetric about x=48.
const LEFT_LEG = 'M0 100L17 100L56.5 8L40 8Z';
const RIGHT_LEG = 'M71 100L88 100L56 8L40 8Z';
// Crossbar: a concave, rising arc that starts on the left foot and runs into the right leg.
const BAR = 'M12 85C30 83 48 70 62 47L68.5 56C55 78 35 90 15 95Z';
// Head: from the roof of the apex over the crest, out to the beak, back along the throat and down into the neck (the right leg).
const HEAD = [
  'M38.5 10.5C43 0.5 58 -2 68 1.5C76 3.5 82 7 90 11.5',           // crest -> forehead -> upper beak, tip at (90, 11.5)
  'C85 13 81.5 14.5 78.5 17.5',                              // lower mandible back
  'C73 21 67.5 22.5 66.8 28C66.6 30 65.8 31.6 65.4 33',      // throat, fillet into the neck
  'L58 42L44 24Z',                                           // closed inside the leg
  'M66.2 6.6a3.1 3.1 0 1 0 0 6.2a3.1 3.1 0 1 0 0-6.2Z',      // eye (even-odd hole)
].join('');

// Feathers: root (on / just inside the left leg), direction (degrees, 180 = left, 90 = up), length, half-width, tip curl.
const feather = ([rx, ry, deg, len, w, curl]) => {
  const a = (deg * Math.PI) / 180;
  const ux = Math.cos(a), uy = -Math.sin(a);
  const nx = -uy, ny = ux;                                   // normal, pointing to the upper side of the feather
  const P = (t, off) => [(rx + ux * len * t + nx * off).toFixed(2), (ry + uy * len * t + ny * off).toFixed(2)].join(' ');
  return `M${rx} ${ry}C${P(0.22, w * 0.9)} ${P(0.66, w * 1.25 + curl * 0.4)} ${P(1, curl)}`
       + `C${P(0.72, -w * 0.95 + curl * 0.3)} ${P(0.3, -w * 1.05)} ${rx} ${ry}Z`;
};
const FEATHERS = [
  [38, 31, 141, 47, 7.4, 3.4],
  [36, 42, 153, 43, 7.0, 2.8],
  [33, 53, 165, 37, 6.4, 2.2],
].map(feather);

module.exports = {
  STROKE,
  wing: FEATHERS.map((d) => ({ d })),
  a: [{ d: LEFT_LEG }, { d: RIGHT_LEG }, { d: BAR }, { d: HEAD, evenodd: true }],
};
