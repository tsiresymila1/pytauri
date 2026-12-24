// The pictures: photographed materials and sky, CC0, from polyhaven.com.
import * as THREE from "three/webgpu";
import { HDRLoader } from "three/addons/loaders/HDRLoader.js";
import asphaltColor from "../assets/asphalt_color.webp";
import asphaltNormal from "../assets/asphalt_normal.webp";
import dryGrassColor from "../assets/drygrass_color.webp";
import fir from "../assets/fir.webp";
import grassColor from "../assets/grass_color.webp";
import grassNormal from "../assets/grass_normal.webp";
import gravelColor from "../assets/gravel_color.webp";
import gravelNormal from "../assets/gravel_normal.webp";
import rockColor from "../assets/rock_color.webp";
import rockNormal from "../assets/rock_normal.webp";
import skyLight from "../assets/sky.hdr?url";
import skyPicture from "../assets/sky.jpg";

export type Assets = Awaited<ReturnType<typeof loadAssets>>;

export async function loadAssets() {
  const loader = new THREE.TextureLoader();
  const load = async (url: string, colorSpace: THREE.ColorSpace) => {
    const texture = await loader.loadAsync(url);
    texture.colorSpace = colorSpace;
    texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
    texture.anisotropy = 8;
    return texture;
  };
  const material = async (color: string, normal: string) => ({
    color: await load(color, THREE.SRGBColorSpace),
    normal: await load(normal, THREE.NoColorSpace),
  });
  const [asphalt, grass, gravel, rock, dryGrass, firTwigs, sky, light] = await Promise.all([
    material(asphaltColor, asphaltNormal),
    material(grassColor, grassNormal),
    material(gravelColor, gravelNormal),
    material(rockColor, rockNormal),
    load(dryGrassColor, THREE.SRGBColorSpace),
    load(fir, THREE.SRGBColorSpace),
    load(skyPicture, THREE.SRGBColorSpace),
    new HDRLoader().loadAsync(skyLight),
  ]);
  return { asphalt, grass, gravel, rock, dryGrass, firTwigs, sky, light };
}
