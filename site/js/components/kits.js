// Club shirts drawn by FPL LAB (FL-353): plain shapes in each club's traditional colours. No crests, sponsors, makers'
// logos, or copies of a season's actual design, and nothing loaded from FPL's servers, so they also work offline.
// KITS[club]: base; sleeves (default base); stripes (second colour, five bands down the body); trim (collar and cuffs);
// gk (the keeper's shirt: one colour, long sleeves). validate.py checks that every club in the data has a kit here.
// A club with no entry (a newly promoted side) gets a plain grey shirt with a "?" on it, never another club's colours.
const KITS = {
  ARS: { base: "#e01b24", sleeves: "#f4f5f6", trim: "#e01b24", gk: "#f2a33c" },
  AVL: { base: "#7a1f3d", sleeves: "#9fcbee", trim: "#9fcbee", gk: "#c9e265" },
  BHA: { base: "#0f5cc0", stripes: "#f4f5f6", trim: "#f4f5f6", gk: "#f2a33c" },
  BOU: { base: "#d4181f", stripes: "#1d1e20", trim: "#1d1e20", gk: "#7fc4e8" },
  BRE: { base: "#f4f5f6", stripes: "#e01b24", sleeves: "#e01b24", trim: "#1d1e20", gk: "#8a63d2" },
  CHE: { base: "#1a45b0", trim: "#f4f5f6", gk: "#c9e265" },
  COV: { base: "#74c1ea", trim: "#14284e", gk: "#ef7fb4" },
  CRY: { base: "#1c49a5", stripes: "#d4202e", trim: "#f4f5f6", gk: "#f3d13b" },
  EVE: { base: "#14379a", trim: "#f3d13b", gk: "#f2a33c" },
  FUL: { base: "#f4f5f6", trim: "#1d1e20", gk: "#c9e265" },
  HUL: { base: "#f29a1f", stripes: "#1d1e20", trim: "#1d1e20", gk: "#7fc4e8" },
  IPS: { base: "#2b55b8", sleeves: "#f4f5f6", trim: "#2b55b8", gk: "#ef7fb4" },
  LEE: { base: "#f4f5f6", trim: "#f3d13b", gk: "#8a63d2" },
  LIV: { base: "#b80f2a", trim: "#f3d13b", gk: "#c9e265" },
  MCI: { base: "#8fc6ec", trim: "#f4f5f6", gk: "#f2a33c" },
  MUN: { base: "#d81e27", trim: "#1d1e20", gk: "#7fc4e8" },
  NEW: { base: "#1d1e20", stripes: "#f4f5f6", trim: "#f4f5f6", gk: "#c9e265" },
  NFO: { base: "#d2141f", trim: "#f4f5f6", gk: "#f3d13b" },
  SUN: { base: "#e01b24", stripes: "#f4f5f6", sleeves: "#f4f5f6", trim: "#e01b24", gk: "#8a63d2" },
  TOT: { base: "#f4f5f6", trim: "#14204a", gk: "#ef7fb4" },
};
const NO_KIT = { base: "#8b8f96", trim: "#5d6168", gk: "#8b8f96", none: true };
const kitCache = {};
function kitSVG(short, keeper) {
  const k = KITS[short] || NO_KIT;
  const base = keeper ? k.gk : k.base, sleeve = keeper ? base : k.sleeves || k.base, trim = keeper ? "#1d1e20" : k.trim;
  const bodyD = "M37 9Q55 24 73 9L90 15L90 60L91 139Q55 145 19 139L20 60L20 15Z";
  // left sleeve and cuff; the right side is the same, mirrored
  const [arm, cuff] = keeper
    ? ["M37 9L20 15Q11 20 9 42L4 106L17 108L22 58Z", "M4.6 98L4 107L17 109L18 100Z"]
    : ["M37 9L20 15Q11 20 8 32L2 54L20 61L22 46Z", "M3.6 48L2 55L20 62L21.6 55Z"];
  const side = `<path d="${arm}" fill="${sleeve}"/><path d="${cuff}" fill="${trim}"/>`;
  const bands = !keeper && k.stripes ? `<g clip-path="url(#b)" fill="${k.stripes}">${[26, 49, 72].map(x => `<path d="M${x} 0h12v145h-12z"/>`).join("")}</g>` : "";
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 110 145" width="110" height="145"><clipPath id="b"><path d="${bodyD}"/></clipPath>
${side}<g transform="matrix(-1 0 0 1 110 0)">${side}</g><path d="${bodyD}" fill="${base}"/>${bands}
<path d="M82 34L90 60L91 139Q83 141.5 75 142Q85 90 82 34Z" fill="#000" fill-opacity=".1"/>
<path d="M20 60L22 38M90 60L88 38" stroke="#000" stroke-opacity=".28" stroke-width="1.5" fill="none"/>
<path d="M37 9Q55 24 73 9L69 6Q55 17 41 6Z" fill="${trim}"/><path d="M41 6Q55 17 69 6Q55 2 41 6Z" fill="#000" fill-opacity=".45"/>
${k.none ? '<text x="55" y="82" text-anchor="middle" font-family="sans-serif" font-weight="700" font-size="44" fill="#fff">?</text>' : ""}</svg>`;
}
// the shirt as an image address, made once per club and kept. An image (not inline SVG) keeps each shirt's ids to itself.
function kitURL(short, keeper) {
  const key = `${short}${keeper ? "-gk" : ""}`;
  return kitCache[key] ||= `data:image/svg+xml,${encodeURIComponent(kitSVG(short, keeper).replace(/\n/g, ""))}`;
}
const shirtURL = p => kitURL(T[p.team]?.short, p.pos === "GKP");
