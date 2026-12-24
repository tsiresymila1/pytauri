// What is painted on the road: tar, wear, lines, crossings, pavements, light of the lamps.
import * as THREE from "three/webgpu";
import {
  color,
  floor,
  fract,
  luminance,
  mix,
  smoothstep,
  step,
  texture,
  uniform,
  uv,
  vec2,
  vec3,
} from "three/tsl";
import type { Node } from "three/webgpu";
import { Lights, STOP } from "../../sim/lights";
import { ROAD, type Track } from "../../sim/track";
import type { Assets } from "../assets";
import { lamps } from "../daylight";
import { LAMP_SPACING } from "../town/streetLamps";
import { bumps, bumpyNormal } from "./textures";

const EDGE_LINE = ROAD - 0.55;
const DASH = 12; // metres from one dash to the next
const WHITE = vec3(0.62);

type Place = Node<"vec2">; // metres left of the centre, metres along the road

export function roadMaterial(track: Track, assets: Assets) {
  const { gravel, rock, asphalt, pavement } = assets;
  const place = uv();
  const side = place.x.abs();
  const patches = texture(rock.color, place.div(vec2(9, 31))).r;
  const grain = texture(gravel.color, place.div(1.7)).r;
  const town = inTheTown(track, place);

  // tyres polish and darken two tracks in each lane
  const rut = (at: number) => side.sub(at).div(0.42).pow(2).negate().exp();
  const wear = rut(1.75).add(rut(3.7));
  const tar = vec3(luminance(texture(asphalt.color, place.div(2.4)).rgb))
    .mul(vec3(3.5, 3.4, 3.25))
    .mul(mix(0.78, 1.2, patches))
    .mul(wear.mul(-0.22).add(1));
  const worn = smoothstep(0.2, 0.5, grain.add(patches.mul(0.3))).mul(0.85);
  const paint = lines(place).max(crossings(track, place));
  const surface = mix(tar, WHITE, paint.mul(worn));

  const beyond = smoothstep(ROAD, ROAD + 0.25, side.add(grain.sub(0.5).mul(0.7)));
  const kerb = step(ROAD + 0.3, side);
  const verge = mix(beyond, kerb, town);
  const stones = texture(gravel.color, place.div(2.2)).rgb.mul(vec3(0.42, 0.37, 0.29));
  const edge = smoothstep(ROAD + 0.56, ROAD + 0.54, side); // the stone of the kerb is lighter
  const slabs = mix(texture(pavement.color, place.div(2.6)).rgb.mul(0.85), vec3(0.24), edge);

  const material = new THREE.MeshStandardNodeMaterial();
  const albedo = mix(surface, mix(stones, slabs, town), verge);
  material.colorNode = albedo;
  material.normalNode = bumpyNormal(
    mix(
      bumps(asphalt.normal, place.div(2.4)).mul(0.55),
      mix(
        bumps(gravel.normal, place.div(2.2)).mul(0.9),
        bumps(pavement.normal, place.div(2.6)),
        town,
      ),
      verge,
    ),
  );
  const polished = wear.mul(-0.16).sub(paint.mul(0.15)).add(0.82);
  material.roughnessNode = mix(polished, mix(0.95, 0.8, town), verge);
  material.emissiveNode = albedo.mul(lampLight(track, place)).mul(town).mul(lamps);
  return material;
}

function inTheTown({ town, step: metres }: Track, place: Place) {
  const start = uniform(town.start * metres);
  const end = uniform((town.start + town.points - 1) * metres);
  return step(start, place.y).mul(step(place.y, end));
}

/** The edges, and the dashes in the middle. */
function lines(place: Place) {
  const line = (at: number, width: number) =>
    smoothstep(width, width - 0.025, place.x.abs().sub(at).abs());
  const dash = smoothstep(0.36, 0.355, fract(place.y.div(DASH)));
  return line(EDGE_LINE, 0.075).max(line(0, 0.065).mul(dash));
}

/** Where people cross: the white bars, and a line before them in each lane. */
function crossings(track: Track, place: Place) {
  const bars = step(fract(place.x.add(0.25)), 0.5).mul(step(place.x.abs(), EDGE_LINE - 0.4));
  return new Lights(track).crossings
    .map((metres) => {
      const along = place.y.sub(uniform(metres));
      const zebra = bars.mul(step(along.abs(), 1.7));
      const way = step(0, place.x).mul(2).sub(1); // the left lane comes the other way
      const stop = step(along.sub(way.mul(STOP)).abs(), 0.2).mul(step(place.x.abs(), EDGE_LINE));
      return zebra.max(stop);
    })
    .reduce((all, one) => all.max(one));
}

/** A pool of warm light under each street lamp, on one side then on the other. */
function lampLight(track: Track, place: Place) {
  const spacing = LAMP_SPACING * track.step;
  const along = place.y.sub(uniform(track.town.start * track.step)).div(uniform(spacing));
  const lamp = floor(along);
  const side = step(0.5, fract(lamp.div(2)))
    .mul(2)
    .sub(1);
  const dy = along.sub(lamp).sub(0.5).mul(spacing);
  const dx = place.x.sub(side.mul(6.6));
  const pool = dx.mul(dx).add(dy.mul(dy)).div(-70).exp();
  return color(0xffb066).mul(pool.mul(5).add(0.12));
}
