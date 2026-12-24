// Grass on the gentle slopes, rock on the steep ones, gravel along the road.
import * as THREE from "three/webgpu";
import {
  attribute,
  luminance,
  mix,
  normalWorldGeometry,
  positionWorld,
  smoothstep,
  texture,
  vec2,
  vec3,
} from "three/tsl";
import type { Assets } from "../assets";
import { skyLight } from "../daylight";
import { bumps, bumpyNormal } from "./textures";

export function terrainMaterial({ grass, dryGrass, rock, gravel }: Assets) {
  const { x, y, z } = positionWorld;
  const flat = positionWorld.xz;
  // the rock photo read very large: patches that hide the repetition of the others
  const patches = texture(rock.color, flat.div(140))
    .r.add(texture(rock.color, flat.div(37)).g)
    .sub(0.55);

  const meadow = mix(
    texture(grass.color, flat.div(3.1)).rgb.mul(vec3(0.95, 1.6, 1.1)),
    texture(dryGrass, flat.div(4.3)).rgb.mul(vec3(0.44, 0.46, 0.34)),
    smoothstep(-0.1, 0.4, patches),
  );
  // seen from the side, a cliff needs its own projection: along x or along z
  const facing = normalWorldGeometry.abs();
  const alongZ = facing.x.greaterThan(facing.z).select(z, x);
  const cliff = texture(rock.color, vec2(alongZ, y).div(11)).rgb;
  const stones = mix(cliff, texture(rock.color, flat.div(13)).rgb, facing.y.pow(3)).mul(0.95);

  const steep = smoothstep(0.86, 0.72, facing.y.add(patches.mul(0.16)));
  const roadside = smoothstep(
    13.5,
    10.5,
    attribute<"float">("toRoad", "float").add(patches.mul(3)),
  );
  const earth = mix(meadow, mix(stones, vec3(luminance(stones)), 0.6), steep);

  const material = new THREE.MeshLambertNodeMaterial();
  const albedo = mix(
    earth,
    texture(gravel.color, flat.div(2.2)).rgb.mul(vec3(0.42, 0.37, 0.29)),
    roadside.mul(0.85),
  );
  material.colorNode = albedo;
  material.normalNode = bumpyNormal(
    mix(
      bumps(grass.normal, flat.div(3.1)).mul(0.7),
      bumps(rock.normal, flat.div(13)).mul(1.3),
      steep,
    ),
  );
  material.emissiveNode = skyLight(albedo, normalWorldGeometry.y);
  return material;
}
