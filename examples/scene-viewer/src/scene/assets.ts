// The photos: sky and materials, CC0, from polyhaven.com.
import * as THREE from "three/webgpu";
import { HDRLoader } from "three/addons/loaders/HDRLoader.js";
import brick from "../assets/finishes/brick.webp";
import granite from "../assets/finishes/granite.webp";
import marble from "../assets/finishes/marble.webp";
import parquet from "../assets/finishes/parquet.webp";
import oak from "../assets/finishes/oak.webp";
import paving from "../assets/finishes/paving.webp";
import slate from "../assets/finishes/slate.webp";
import stone from "../assets/finishes/stone.webp";
import concrete from "../assets/concrete_color.webp";
import grass from "../assets/grass_color.webp";
import plaster from "../assets/plaster_color.webp";
import skyLight from "../assets/sky.hdr?url";
import skyPicture from "../assets/sky.jpg";
import tiles from "../assets/tiles_color.webp";
import wood from "../assets/wood_color.webp";

const FILES = 15;

/**
 * Anisotropic filtering, for floors seen at an angle. Not on Linux: without a graphics
 * driver, Mesa takes minutes to compile it.
 */
export const SHARPNESS = navigator.userAgent.includes("Linux") ? 1 : 4;

export type Photo = {
  map: THREE.Texture;
  /** What to multiply it by, so that the colour of the file is the one that is seen. */
  neutral: THREE.Color;
  metres: number; // size of the photo in reality
  strength: number; // 0: only the colour of the file, 1: all the contrast of the photo
};

export type Assets = Awaited<ReturnType<typeof loadAssets>>;

/** A photo laid side by side with itself. */
export function repeated(map: THREE.Texture) {
  map.colorSpace = THREE.SRGBColorSpace;
  map.wrapS = map.wrapT = THREE.RepeatWrapping;
  map.anisotropy = SHARPNESS;
  return map;
}

/** One tile of a floor, 60 cm wide, with its joints: drawn here, the file has the colour. */
function floorTiles(): Photo {
  const side = 512;
  const joint = 3; // points: 3.5 mm
  const canvas = Object.assign(document.createElement("canvas"), { width: side, height: side });
  const pen = canvas.getContext("2d")!;
  pen.fillStyle = "#9d9c98";
  pen.fillRect(0, 0, side, side);
  pen.fillStyle = "#fff";
  pen.fillRect(joint / 2, joint / 2, side - joint, side - joint);
  const map = repeated(new THREE.CanvasTexture(canvas));
  return { map, metres: 0.6, strength: 1, neutral: new THREE.Color(1, 1, 1) };
}

/** `onPart`: called with how much is loaded, from 0 to 1. */
export async function loadAssets(onPart: (part: number) => void) {
  let loaded = 0;
  const count = <T>(result: T) => {
    onPart(++loaded / FILES);
    return result;
  };
  const loader = new THREE.TextureLoader();
  const picture = async (url: string) => {
    const map = await loader.loadAsync(url).then(count);
    map.colorSpace = THREE.SRGBColorSpace;
    return map;
  };
  /** `mean`: the average colour of the photo, 0 to 255. */
  const photo = async (
    url: string,
    metres: number,
    strength: number,
    ...mean: number[]
  ): Promise<Photo> => {
    const map = await picture(url);
    repeated(map);
    const [r, g, b] = mean.map((v) => v / 255);
    const average = new THREE.Color().setRGB(r, g, b, THREE.SRGBColorSpace);
    return {
      map,
      metres,
      strength,
      neutral: new THREE.Color(1 / average.r, 1 / average.g, 1 / average.b),
    };
  };
  const [
    sky,
    light,
    woodPhoto,
    concretePhoto,
    plasterPhoto,
    tilesPhoto,
    grassPhoto,
    brickPhoto,
    stonePhoto,
    marblePhoto,
    granitePhoto,
    parquetPhoto,
    slatePhoto,
    pavingPhoto,
    joineryPhoto,
  ] = await Promise.all([
    picture(skyPicture),
    new HDRLoader().loadAsync(skyLight).then(count),
    photo(wood, 1.6, 1, 121, 88, 57),
    photo(concrete, 3, 0.35, 119, 110, 90),
    photo(plaster, 3, 0.18, 171, 162, 161),
    photo(tiles, 3, 1, 145, 79, 44),
    photo(grass, 4, 1, 80, 61, 22),
    photo(brick, 1.7, 1, 100, 74, 60),
    photo(stone, 2, 1, 95, 69, 48),
    photo(marble, 1.5, 0.35, 177, 157, 121),
    photo(granite, 2.3, 0.8, 78, 79, 78),
    photo(parquet, 3.4, 1, 147, 112, 77),
    photo(slate, 3, 0.5, 144, 134, 117),
    photo(paving, 2.2, 0.9, 115, 102, 81),
    photo(oak, 1.2, 0.35, 162, 118, 84), // no joints of boards on the frame of a window
  ]);
  const photos = {
    wood: woodPhoto,
    concrete: concretePhoto,
    plaster: plasterPhoto,
    tiles: tilesPhoto,
    ceramic: floorTiles(),
    grass: grassPhoto,
    brick: brickPhoto,
    stone: stonePhoto,
    marble: marblePhoto,
    granite: granitePhoto,
    parquet: parquetPhoto,
    slate: slatePhoto,
    paving: pavingPhoto,
    joinery: joineryPhoto,
  };
  return { sky, light, grass: grassPhoto, photos };
}
