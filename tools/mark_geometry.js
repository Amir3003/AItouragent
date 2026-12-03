// Geometry of the Altolite AI emblem: the silhouette of the reference logo (tools/reference/altolite-reference.png),
// vectorised and smoothed by tools/vectorize_logo.py into tools/mark_path.json:
//   wing : the left wing with its three feathers
//   body : the letter A, the rising-arc crossbar and the right vertex that becomes the bird's head with its beak
// The two shapes overlap slightly (same colour) so that the wing can be measured separately from the letter.
const trace = require('./mark_path.json');

module.exports = {
  STROKE: 0,
  wing: [{ d: trace.wing, evenodd: true }],
  a: [{ d: trace.body, evenodd: true }],
};
