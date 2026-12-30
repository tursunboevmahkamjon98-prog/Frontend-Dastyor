import Image from "next/image";
import type { MaterialType } from "@/lib/api";

export type Art = MaterialType | "step1" | "step2" | "step3"
  | "uy" | "papka" | "profil" | "samolyot" | "globus" | "qulf" | "hamyon" | "sovga" | "kutubxona";

/** One of the Rahnamo pictures; decorative, the text beside it carries the meaning.
 *  Flat drawings from public/art. The 3D renders of the same objects are kept in
 *  public/art3d (.webp) under the same names. */
export default function Art3D({ name, size, className = "", priority }: {
  name: Art;
  size: number;
  className?: string;
  priority?: boolean;
}) {
  return (
    <Image
      src={`/art/${name}.svg`}
      alt=""
      width={size}
      height={size}
      priority={priority}
      unoptimized
      draggable={false}
      className={`pointer-events-none shrink-0 select-none object-contain ${className}`}
    />
  );
}
